#!/usr/bin/env bash
# Build the requirements index and run the trace checks (tools/req_index.py).
# Run ./index.sh --help for the options.
set -euo pipefail

cd "$(dirname "$0")"

usage() {
    cat <<'EOF'
Usage: ./index.sh [options]

Rebuild output/index/req-index.txt from the .sdoc files and check them.
The index is generated only: never edit it, run this script again.
Nothing in requirements/ is changed.

Options:
  (none)          rebuild the index and print errors, warnings and info
  -q, --quiet     print only errors and the summary
      --no-info   hide the INFO lines
      --verify    only say whether the index matches the .sdoc files
                  (exit code 3 if it is out of date)
  -f, --find TEXT print the index lines that contain TEXT (no rebuild),
                  e.g. ./index.sh --find CUS-OWN-001
  -h, --help      Show this help

Exit code: 0 = ok, 1 = errors found, 3 = index out of date (--verify).
EOF
}

die() { echo "Error: $*" >&2; exit 2; }

ARGS=()
while [ $# -gt 0 ]; do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        -q|--quiet) ARGS+=(--quiet); shift ;;
        --no-info) ARGS+=(--no-info); shift ;;
        --verify) ARGS+=(--verify); shift ;;
        -f|--find)
            [ $# -ge 2 ] || die "$1 needs a text"
            [ -f output/index/req-index.txt ] || die "no index yet: run ./index.sh first"
            grep -F -- "$2" output/index/req-index.txt || echo "No index line contains '$2'."
            exit 0 ;;
        *) usage >&2; die "unknown option: $1" ;;
    esac
done

# Any Python 3 will do, the script uses only the standard library.
# The environments are tried first (Windows or Linux/macOS layout).
find_python() {
    local env exe
    for env in myenv .venv "$HOME/strictdoc-env"; do
        for exe in "$env/Scripts/python.exe" "$env/bin/python"; do
            if [ -x "$exe" ] && "$exe" -c "" >/dev/null 2>&1; then echo "$exe"; return 0; fi
        done
    done
    for exe in python3 python py; do
        if command -v "$exe" >/dev/null 2>&1 && "$exe" -c "" >/dev/null 2>&1; then echo "$exe"; return 0; fi
    done
    return 1
}

PY="$(find_python)" || die "Python 3.10 or newer is needed."
exec "$PY" tools/req_index.py "${ARGS[@]+"${ARGS[@]}"}"
