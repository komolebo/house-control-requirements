#!/usr/bin/env python3
"""Build a small index of all requirements and check their trace links.

GENERATED OUTPUT ONLY. Never edit the index by hand: rerun this script.

The index holds, per requirement: UID, STATUS, TITLE, parent and child
UIDs, and where it is (file and line). It deliberately holds NO wording
(STATEMENT, RATIONALE, COMMENT): the .sdoc files are the only place where
a requirement's text lives, so there is no second copy that could drift.

The header records the build time and a SHA-256 fingerprint of every .sdoc
file. `--verify` recomputes the fingerprints and says whether the index
still matches the files (exit code 3 if it is stale).

Checks (exit code 1 if any ERROR):
  ERROR  duplicate UID
  ERROR  STATUS missing or not one of the values in requirements.sgra
  ERROR  link to a UID that does not exist (broken link)
  ERROR  link to itself, or to a section instead of a requirement
  ERROR  one-sided link: a Child relation with no matching Parent relation
         on the other requirement (only Parent relations are used here,
         children are derived from them)
  ERROR  requirements.sgra files differ between folders
  WARN   link to the wrong level (SYS must point to CUS, technical to SYS)
  WARN   SYS or technical requirement with no parent (orphan)
  WARN   UID does not match <LEVEL>-<FEATURE>-<NNN> or the file's level
  INFO   CUS or SYS requirement with no child yet (not covered below)

Test cases and checks (4_tests) get the same UID, STATUS and broken link
checks. They also get a WARN when they link to no requirement, when their
UID is not TST-/VER-<LEVEL>-<FEATURE>-<NNN>, or when they link to another
level than their file is for. They are not counted as children, so they
never hide a requirement that is not covered below.

Usage (Git Bash, from the repository folder):
  python tools/req_index.py            build index + run checks
  python tools/req_index.py --verify   only say if the index is up to date
  python tools/req_index.py --quiet    print only ERRORs and the summary
  python tools/req_index.py --no-info  hide INFO lines

Only the Python standard library is used. Nothing in requirements/ is
ever written.
"""

import argparse
import datetime as dt
import hashlib
import os
import re
import sys
from collections import OrderedDict, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQ_DIR = os.path.join(ROOT, "requirements")
OUT_FILE = os.path.join(ROOT, "output", "index", "req-index.txt")
FOLDERS = ["0_about", "1_customer", "2_system", "3_technical", "4_tests"]

# Level of each folder, and which level a parent link must point to.
FOLDER_LEVEL = {"1_customer": "CUS", "2_system": "SYS", "3_technical": "TECH"}
PARENT_LEVEL = {"SYS": "CUS", "TECH": "SYS"}

# Elements with a UID and links, and the requirements each test file checks.
NODE_KINDS = ("REQUIREMENT", "TEST_CASE", "CHECK")
TEST_FOLDER = "4_tests"
TEST_TARGET = {
    "component_core": "CORE", "component_cloud": "CLOUD",
    "component_webapp": "WEB", "component_front": "FRONT",
    "component_devices": "DEV", "component_bridge": "BRIDGE",
    "integration": "PROTO", "system": "SYS", "acceptance": "CUS",
}

TEST_UID_RE = re.compile(r"^(TST|VER)-([A-Z]+)-([A-Z0-9]+)-(\d{3})$")
UID_RE = re.compile(r"^([A-Z]+)-([A-Z0-9]+)-(\d{3})$")
ELEMENT_RE = re.compile(r"^\[(\[?/?)([A-Z_]+)\]?\]\s*$")
FIELD_RE = re.compile(r"^([A-Z_]+):\s?(.*)$")


def sdoc_files():
    files = []
    for folder in FOLDERS:
        path = os.path.join(REQ_DIR, folder)
        if not os.path.isdir(path):
            continue
        for name in sorted(os.listdir(path)):
            if name.endswith(".sdoc"):
                files.append(os.path.join(folder, name).replace("\\", "/"))
    return files


def level_of(uid, folder):
    if folder in ("1_customer", "2_system"):
        return FOLDER_LEVEL[folder]
    if folder == "3_technical":
        return "TECH"
    return None


def uid_level(uid):
    prefix = uid.split("-", 1)[0]
    if prefix in ("CUS", "SYS"):
        return prefix
    return "TECH"


def parse(relpath):
    """Return (requirements, section_uids) of one .sdoc file.

    Each requirement is a dict: uid, status, title, line, parents, children.
    Multi-line field values (>>> ... <<<) are skipped, never stored.
    """
    with open(os.path.join(REQ_DIR, relpath), encoding="utf-8-sig") as f:
        lines = f.read().splitlines()

    reqs, sections = [], []
    cur = None          # current element dict
    in_block = False    # inside a >>> ... <<< value
    in_rel = False      # inside RELATIONS:
    rel_type = None

    def close():
        nonlocal cur
        if cur is not None:
            if cur["kind"] in NODE_KINDS:
                reqs.append(cur)
            elif cur.get("uid"):
                sections.append(cur["uid"])
        cur = None

    for n, line in enumerate(lines, 1):
        if in_block:
            if line.strip() == "<<<":
                in_block = False
            continue
        m = ELEMENT_RE.match(line)
        if m:
            close()
            in_rel = False
            if not m.group(1).startswith("[/") and m.group(1) != "/":
                cur = {"kind": m.group(2), "uid": None, "status": None,
                       "title": None, "line": n, "parents": [],
                       "children": []}
            continue
        if cur is None:
            continue
        if in_rel:
            s = line.strip()
            if s.startswith("- TYPE:"):
                rel_type = s.split(":", 1)[1].strip()
                continue
            if s.startswith("VALUE:"):
                val = s.split(":", 1)[1].strip()
                if rel_type == "Parent":
                    cur["parents"].append((val, n))
                elif rel_type == "Child":
                    cur["children"].append((val, n))
                continue
            if s.startswith("ROLE:") or s == "":
                if s == "":
                    in_rel = False
                continue
            in_rel = False
        m = FIELD_RE.match(line)
        if not m:
            continue
        name, value = m.group(1), m.group(2).strip()
        if value == ">>>":
            in_block = True
            continue
        if name == "RELATIONS":
            in_rel = True
        elif name == "UID":
            cur["uid"] = value
        elif name == "STATUS":
            cur["status"] = value
        elif name == "TITLE":
            cur["title"] = value
    close()
    return reqs, sections


def allowed_statuses():
    """STATUS values from the grammar files; also check they are identical."""
    texts, problems = {}, []
    for folder in FOLDERS:
        p = os.path.join(REQ_DIR, folder, "requirements.sgra")
        if os.path.isfile(p):
            with open(p, encoding="utf-8-sig") as f:
                texts[folder] = f.read().replace("\r\n", "\n")
    if len(set(texts.values())) > 1:
        problems.append("requirements.sgra differs between folders: "
                        + ", ".join(sorted(texts)))
    values = set()
    for t in texts.values():
        m = re.search(r"TITLE: STATUS\s*\n\s*TYPE: SingleChoice\(([^)]*)\)", t)
        if m:
            values |= {v.strip() for v in m.group(1).split(",")}
    return values, problems


def fingerprint(relpath):
    h = hashlib.sha256()
    with open(os.path.join(REQ_DIR, relpath), "rb") as f:
        h.update(f.read())
    return h.hexdigest()[:16]


def read_index_fingerprints():
    fps = OrderedDict()
    if not os.path.isfile(OUT_FILE):
        return None
    with open(OUT_FILE, encoding="utf-8") as f:
        for line in f:
            if not line.startswith("#"):
                break
            m = re.match(r"^# sha256 (\S+) (\S+)$", line.strip())
            if m:
                fps[m.group(2)] = m.group(1)
    return fps


def verify():
    old = read_index_fingerprints()
    if old is None:
        print("Index missing: run python tools/req_index.py")
        return 3
    now = OrderedDict((p, fingerprint(p)) for p in sdoc_files())
    changed = [p for p in set(old) | set(now) if old.get(p) != now.get(p)]
    if changed:
        print("Index is STALE, changed since build: " + ", ".join(sorted(changed)))
        return 3
    print("Index is up to date with all %d .sdoc files." % len(now))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--no-info", action="store_true")
    args = ap.parse_args()
    if args.verify:
        return verify()

    files = sdoc_files()
    statuses, problems = allowed_statuses()
    errors = ["ERROR " + p for p in problems]
    warns, infos = [], []

    per_file = OrderedDict()
    by_uid = {}
    section_uids = {}
    for rel in files:
        reqs, secs = parse(rel)
        folder = rel.split("/")[0]
        per_file[rel] = reqs
        for s in secs:
            section_uids.setdefault(s, "%s:%s" % (rel, "?"))
        for r in reqs:
            r["file"], r["folder"] = rel, folder
            where = "%s:%d" % (rel, r["line"])
            uid = r["uid"]
            if not uid:
                errors.append("ERROR %s requirement without UID" % where)
                continue
            if uid in by_uid:
                o = by_uid[uid]
                errors.append("ERROR %s duplicate UID %s (also %s:%d)"
                              % (where, uid, o["file"], o["line"]))
            else:
                by_uid[uid] = r
            if not r["status"]:
                errors.append("ERROR %s %s has no STATUS" % (where, uid))
            elif statuses and r["status"] not in statuses:
                errors.append("ERROR %s %s invalid STATUS '%s'"
                              % (where, uid, r["status"]))
            if not r["title"]:
                errors.append("ERROR %s %s has no TITLE" % (where, uid))
            if folder == TEST_FOLDER:
                m = TEST_UID_RE.match(uid)
                want = "TST" if r["kind"] == "TEST_CASE" else "VER"
                if not m or m.group(1) != want:
                    warns.append("WARN  %s %s does not match "
                                 "%s-LEVEL-FEATURE-NNN" % (where, uid, want))
                continue
            m = UID_RE.match(uid)
            lvl = level_of(uid, folder)
            if not m:
                warns.append("WARN  %s %s does not match LEVEL-FEATURE-NNN"
                              % (where, uid))
            elif lvl and uid_level(uid) != lvl:
                warns.append("WARN  %s %s prefix does not fit folder %s"
                             % (where, uid, folder))

    # Links. Children are derived from Parent relations.
    derived_children = defaultdict(list)
    for uid, r in by_uid.items():
        where = r["file"]
        for target, ln in r["parents"]:
            loc = "%s:%d" % (where, ln)
            if target == uid:
                errors.append("ERROR %s %s is its own parent" % (loc, uid))
            elif target in section_uids and target not in by_uid:
                errors.append("ERROR %s %s parent %s is a section"
                              % (loc, uid, target))
            elif target not in by_uid:
                errors.append("ERROR %s %s broken link: parent %s does not exist"
                              % (loc, uid, target))
            elif by_uid[target]["folder"] == TEST_FOLDER:
                errors.append("ERROR %s %s parent %s is a test, not a "
                              "requirement" % (loc, uid, target))
            elif r["folder"] == TEST_FOLDER:
                name = os.path.basename(where)[:-len(".sdoc")]
                want = TEST_TARGET.get(name)
                got = target.split("-", 1)[0]
                if want and got != want:
                    warns.append("WARN  %s %s links to %s, expected a %s "
                                 "requirement" % (loc, uid, target, want))
            else:
                derived_children[target].append(uid)
                want = PARENT_LEVEL.get(uid_level(uid))
                got = uid_level(target)
                if want and got != want:
                    warns.append("WARN  %s %s parent %s is %s, expected %s"
                                 % (loc, uid, target, got, want))
        for target, ln in r["children"]:
            loc = "%s:%d" % (where, ln)
            t = by_uid.get(target)
            if t is None:
                errors.append("ERROR %s %s broken link: child %s does not exist"
                              % (loc, uid, target))
            elif uid not in [p for p, _ in t["parents"]]:
                errors.append("ERROR %s %s one-sided link: child %s does not "
                              "list %s as Parent" % (loc, uid, target, uid))
        if len(set(p for p, _ in r["parents"])) != len(r["parents"]):
            warns.append("WARN  %s:%d %s lists the same parent twice"
                         % (where, r["line"], uid))

    for uid, r in by_uid.items():
        if r["folder"] == TEST_FOLDER:
            if not r["parents"]:
                warns.append("WARN  %s:%d %s links to no requirement"
                             % (r["file"], r["line"], uid))
            continue
        lvl = uid_level(uid)
        if lvl in ("SYS", "TECH") and not r["parents"]:
            warns.append("WARN  %s:%d %s has no parent (orphan)"
                         % (r["file"], r["line"], uid))
        if lvl in ("CUS", "SYS") and not derived_children.get(uid) \
                and r["status"] not in ("Rejected", "Deprecated"):
            infos.append("INFO  %s:%d %s has no child yet"
                         % (r["file"], r["line"], uid))

    # Write the index.
    now = dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    out = [
        "# GENERATED by tools/req_index.py - DO NOT EDIT, rerun the script.",
        "# No requirement wording here on purpose: read STATEMENT etc. from",
        "# the .sdoc file at the given line. The .sdoc files are the source.",
        "# built %s" % now,
    ]
    for rel in files:
        out.append("# sha256 %s %s" % (fingerprint(rel), rel))
    out.append("# columns: UID | STATUS | TITLE | ^parents | vchildren | line")
    total = tests = 0
    for rel, reqs in per_file.items():
        if not reqs:
            continue
        out.append("")
        out.append("## %s (%d)" % (rel, len(reqs)))
        for r in reqs:
            uid = r["uid"] or "?"
            kids = sorted(set(derived_children.get(uid, []))
                          | set(c for c, _ in r["children"]))
            out.append("%s|%s|%s|^%s|v%s|L%d" % (
                uid, r["status"] or "?", r["title"] or "?",
                ",".join(p for p, _ in r["parents"]),
                ",".join(kids), r["line"]))
            if r["folder"] == TEST_FOLDER:
                tests += 1
            else:
                total += 1
    os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
    with open(OUT_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")

    shown = errors if args.quiet else \
        errors + warns + ([] if args.no_info else infos)
    for line in shown:
        print(line)
    size = os.path.getsize(OUT_FILE)
    print("%d requirements, %d test cases and checks, %d errors, %d warnings, %d info. Index: %s (%.1f KB)"
          % (total, tests, len(errors), len(warns), len(infos),
             os.path.relpath(OUT_FILE, ROOT).replace("\\", "/"), size / 1024))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
