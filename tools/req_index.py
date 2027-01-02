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

Test coverage (written to output/index/coverage.txt, one line for each
requirement). TEST_COVERAGE in a requirement is empty or one of:
  Complete [code]            its linked tests check every rule in its text
  Not needed [code]: reason  it needs no test of its own level
The code is a fingerprint of the title, the statement and the list of linked
tests; coverage.txt gives the current one. States:
  none      no test is linked
  planned   tests are linked, but one is missing or not approved, or
            TEST_COVERAGE is not set yet
  own       its own tests are complete, but something below it is not
  covered   its own tests and those of everything below it are complete
  ERROR  TEST_COVERAGE has another form, its code no longer fits, or it is
         set while the requirement is not Approved
  WARN   the text changed since the last commit, but STATUS is still Approved
         (requirements and test cases; needs git)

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
import subprocess
import sys
from collections import OrderedDict, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQ_DIR = os.path.join(ROOT, "requirements")
OUT_FILE = os.path.join(ROOT, "output", "index", "req-index.txt")
COV_FILE = os.path.join(ROOT, "output", "index", "coverage.txt")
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

# The kinds of test each type of requirement needs. Any other type needs a
# component test. A CHECK (inspection, measurement, certification) linked to
# the requirement counts instead of them.
NEEDED_TESTS = {"CUS": ["acceptance"], "SYS": ["system"],
                "PROTO": ["contract", "system integration"]}
INTEGRATION_SECTIONS = {"Contract tests": "contract",
                        "System integration tests": "system integration"}
COVERAGE_RE = re.compile(
    r"^(?:(Complete) \[([0-9a-f]{8})\]|(Not needed) \[([0-9a-f]{8})\]: \S.*)$")
# The fields whose wording counts as the text of a requirement or test.
TEXT_FIELDS = ("TITLE", "STATEMENT", "EXPECTED")

# Coverage states, and the types of requirement: UID prefix and name.
STATES = ("covered", "own", "planned", "none")
TYPE_NAMES = OrderedDict([
    ("CUS", "Customer"), ("SYS", "System"), ("CORE", "Core"),
    ("CLOUD", "Cloud"), ("WEB", "Web app"), ("FRONT", "Front end"),
    ("DEV", "Devices"), ("BRIDGE", "Bridge"), ("PROTO", "Protocol")])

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
    """Return (requirements, section_uids) of one .sdoc file."""
    with open(os.path.join(REQ_DIR, relpath), encoding="utf-8-sig") as f:
        return parse_text(f.read())


def parse_text(text):
    """Return (requirements, section_uids) of the text of a .sdoc file.

    Each requirement is a dict: uid, status, title, line, parents, children,
    coverage, sections (titles, outermost first) and text (the wording of
    TEXT_FIELDS, used only to notice changes and never written out).
    """
    lines = text.splitlines()
    reqs, sections = [], []
    stack = []          # open [[SECTION]] elements
    block_field = None  # field of the current >>> ... <<< value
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
            elif cur is not None and block_field in TEXT_FIELDS:
                cur["text"].setdefault(block_field, []).append(line)
            continue
        m = ELEMENT_RE.match(line)
        if m:
            close()
            in_rel = False
            if m.group(1) == "[/" and stack:
                stack.pop()
            if not m.group(1).startswith("[/") and m.group(1) != "/":
                cur = {"kind": m.group(2), "uid": None, "status": None,
                       "title": None, "line": n, "parents": [],
                       "children": [], "coverage": "", "text": {},
                       "sections": [x["title"] for x in stack]}
                if m.group(1) == "[":
                    stack.append(cur)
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
            in_block, block_field = True, name
            if name == "TEST_COVERAGE":
                cur["coverage"] = ">>>"     # not allowed, reported later
            continue
        if name in TEXT_FIELDS:
            cur["text"][name] = [value]
        if name == "RELATIONS":
            in_rel = True
        elif name == "UID":
            cur["uid"] = value
        elif name == "STATUS":
            cur["status"] = value
        elif name == "TITLE":
            cur["title"] = value
        elif name == "TEST_COVERAGE":
            cur["coverage"] = value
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


def wording(r):
    """The text of a requirement or test; spaces and line breaks don't count."""
    return "\n".join("%s %s" % (k, " ".join(" ".join(r["text"][k]).split()))
                     for k in TEXT_FIELDS if k in r["text"])


def coverage_code(r, tests):
    data = wording(r) + "\n" + ",".join(sorted(t["uid"] for t in tests))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()[:8]


def test_kind(t):
    """The kind of one test case, or None if its place does not tell."""
    name = os.path.basename(t["file"])[:-len(".sdoc")]
    if name == "integration":
        for title in t["sections"]:
            if title in INTEGRATION_SECTIONS:
                return INTEGRATION_SECTIONS[title]
        return None
    return "component" if name.startswith("component_") else name


def committed_wording(files):
    """{uid: wording} in the last commit, for the .sdoc files changed since.

    None if git cannot tell, so that the caller can say so.
    """
    def git(*args):
        return subprocess.run(("git", "-C", ROOT) + args, check=True,
                              capture_output=True).stdout.decode("utf-8-sig")
    old = {}
    try:
        changed = git("diff", "--name-only", "--no-renames", "--relative",
                      "HEAD", "--", "requirements").splitlines()
        present = git("ls-tree", "-r", "--name-only", "HEAD", "--",
                      "requirements").splitlines()
        for path in changed:
            if path.endswith(".sdoc") and path in present:
                for r in parse_text(git("show", "HEAD:./" + path))[0]:
                    old[r["uid"]] = wording(r)
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError):
        return None
    return old


def coverage_counts(cover):
    """{type name: {state: number}} in the order of TYPE_NAMES, "All" first."""
    counts = OrderedDict((p, None) for p in TYPE_NAMES)
    total = dict.fromkeys(STATES, 0)
    for uid, (state, _, _) in cover.items():
        prefix = uid.split("-", 1)[0]
        if not counts.get(prefix):
            counts[prefix] = dict.fromkeys(STATES, 0)
        counts[prefix][state] += 1
        total[state] += 1
    out = OrderedDict([("All", total)])
    for prefix, c in counts.items():
        if c:
            out[TYPE_NAMES.get(prefix, prefix)] = c
    return out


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
    return build(args.quiet, args.no_info)[0]


def build(quiet=False, no_info=False):
    """Check the files, write the index and the coverage list, print the
    problems. Returns (exit code, coverage); tools/coverage_report.py makes
    the coverage page from it, so the numbers are counted only here."""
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

    # Text changed since the last commit, but still Approved.
    old = committed_wording(files)
    if old is None:
        warns.append("WARN  git cannot show the last commit: changed texts "
                     "that are still Approved are not checked")
    for uid, before in (old or {}).items():
        r = by_uid.get(uid)
        if r and r["status"] == "Approved" and wording(r) != before:
            warns.append("WARN  %s:%d %s text changed since the last commit: "
                         "set STATUS to Draft, unless the new text is already "
                         "approved" % (r["file"], r["line"], uid))

    # Test coverage.
    tests_of = defaultdict(list)
    for uid, r in by_uid.items():
        if r["folder"] == TEST_FOLDER \
                and r["status"] not in ("Rejected", "Deprecated"):
            for target in sorted(set(p for p, _ in r["parents"])):
                tests_of[target].append(r)
    cover = OrderedDict()   # uid -> [state, missing, code]
    for uid, r in by_uid.items():
        if r["folder"] == TEST_FOLDER \
                or r["status"] in ("Rejected", "Deprecated"):
            continue
        where = "%s:%d" % (r["file"], r["line"])
        linked = tests_of[uid]
        code = coverage_code(r, linked)
        need = NEEDED_TESTS.get(uid.split("-", 1)[0], ["component"])
        have = {test_kind(t) for t in linked if t["kind"] == "TEST_CASE"}
        checked = any(t["kind"] == "CHECK" for t in linked)
        todo = [] if checked else ["no %s test" % k for k in need
                                   if k not in have]
        waiting = [t["uid"] for t in linked if t["status"] != "Approved"]
        if waiting:
            todo.append("not approved: " + ",".join(waiting))
        mark = r["coverage"]
        m = COVERAGE_RE.match(mark)
        ok = False
        if mark and not m:
            errors.append("ERROR %s %s TEST_COVERAGE must be 'Complete "
                          "[code]' or 'Not needed [code]: reason'"
                          % (where, uid))
        elif mark and (m.group(2) or m.group(4)) != code:
            errors.append("ERROR %s %s its text or its tests changed after "
                          "TEST_COVERAGE was set: check again and clear it"
                          % (where, uid))
            todo.append("check again")
        elif mark and r["status"] != "Approved":
            errors.append("ERROR %s %s TEST_COVERAGE is set, but STATUS is %s:"
                          " clear it" % (where, uid, r["status"]))
        elif mark and m.group(3):
            ok, todo = not waiting, [t for t in todo
                                     if t.startswith("not approved")]
        elif mark:
            ok = not todo
        if not mark:
            todo.append("TEST_COVERAGE not set")
        cover[uid] = ["own" if ok else "planned" if linked else "none",
                      todo, code]

    def is_covered(uid, path=()):
        if uid in path:         # a loop in the links adds nothing
            return True
        return cover[uid][0] in ("own", "covered") and all(
            is_covered(c, path + (uid,))
            for c in derived_children.get(uid, []) if c in cover)
    full = [uid for uid in cover if is_covered(uid)]
    for uid in full:
        cover[uid][0] = "covered"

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

    lines = ["# GENERATED by tools/req_index.py - DO NOT EDIT, rerun the script.",
             "# built %s" % now,
             "# columns: UID | state | tests | what is missing | code"]
    for uid, (state, todo, code) in cover.items():
        lines.append("%s|%s|%s|%s|%s" % (
            uid, state, ",".join(sorted(t["uid"] for t in tests_of[uid])),
            "; ".join(todo), code))
    with open(COV_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    shown = errors if quiet else \
        errors + warns + ([] if no_info else infos)
    for line in shown:
        print(line)
    size = os.path.getsize(OUT_FILE)
    print("%d requirements, %d test cases and checks, %d errors, %d warnings, %d info. Index: %s (%.1f KB)"
          % (total, tests, len(errors), len(warns), len(infos),
             os.path.relpath(OUT_FILE, ROOT).replace("\\", "/"), size / 1024))
    count = coverage_counts(cover)["All"]
    print("Test coverage: %d of %d fully covered, %d own tests complete, "
          "%d planned, %d without a test. List: %s"
          % (count["covered"], len(cover), count["own"], count["planned"],
             count["none"], os.path.relpath(COV_FILE, ROOT).replace("\\", "/")))
    return (1 if errors else 0), cover


if __name__ == "__main__":
    sys.exit(main())
