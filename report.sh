#!/usr/bin/env bash
# Generate a report from the requirements/ folder, with StrictDoc or, for the
# test coverage, with tools/coverage_report.py.
# Run ./report.sh --help for the options.
set -euo pipefail

cd "$(dirname "$0")"

FORMAT="html"
OUT_DIR="output"
OPEN=0

usage() {
    cat <<'EOF'
Usage: ./report.sh [options]

Generate a report from the requirements/ folder.

Options:
  -f, --format FORMAT   Report format (default: html):
                          html      web pages, start at index.html
                          pdf       one PDF per document (needs Google Chrome)
                          excel     one .xlsx per document
                          json      machine-readable JSON
                          reqif     ReqIF, for exchange with other tools
                          rst       reStructuredText
                          coverage  test coverage page with charts; also saves
                                    today's numbers in docs/coverage-history.csv
  -o, --output DIR      Folder for the report (default: output)
      --open            Open the report when it is ready
  -h, --help            Show this help

Examples:
  ./report.sh --open                     HTML report, opened in the browser
  ./report.sh --format coverage --open   test coverage page, opened in the browser

The Python environment is taken from myenv/, .venv/ or ~/strictdoc-env/,
whichever exists first. If none exists, .venv/ is created and the packages
in requirements.txt are installed into it. The coverage format needs only
Python 3.10 or newer, not StrictDoc.
EOF
}

die() { echo "Error: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case "$1" in
        -f|--format) [ $# -ge 2 ] || die "$1 needs a value"; FORMAT="$2"; shift 2 ;;
        -o|--output) [ $# -ge 2 ] || die "$1 needs a value"; OUT_DIR="$2"; shift 2 ;;
        --open) OPEN=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; die "unknown option: $1" ;;
    esac
done

# Report format -> StrictDoc format and the folder StrictDoc writes it to.
case "$FORMAT" in
    html)  SD_FORMAT="html";       RESULT="$OUT_DIR/html/index.html" ;;
    pdf)   SD_FORMAT="html2pdf";   RESULT="$OUT_DIR/html2pdf/pdf" ;;
    excel) SD_FORMAT="excel";      RESULT="$OUT_DIR/excel" ;;
    json)  SD_FORMAT="json";       RESULT="$OUT_DIR/json" ;;
    reqif) SD_FORMAT="reqif-sdoc"; RESULT="$OUT_DIR/reqif" ;;
    rst)   SD_FORMAT="rst";        RESULT="$OUT_DIR/rst" ;;
    coverage) SD_FORMAT="";        RESULT="$OUT_DIR/coverage/index.html" ;;
    *) die "unknown format '$FORMAT'. Use html, pdf, excel, json, reqif, rst or coverage." ;;
esac

# Say where the report is, and open it if asked.
finish() {
    [ -e "$RESULT" ] || die "the export finished, but $RESULT was not found."
    echo
    echo "Report ready: $RESULT"

    if [ "$OPEN" -eq 1 ]; then
        if command -v cygpath >/dev/null 2>&1; then
            cmd.exe //c start "" "$(cygpath -w "$RESULT")"
        elif command -v xdg-open >/dev/null 2>&1; then
            xdg-open "$RESULT"
        elif command -v open >/dev/null 2>&1; then
            open "$RESULT"
        else
            echo "Cannot open it automatically on this system."
        fi
    fi
}

# The coverage page needs only Python, not StrictDoc.
if [ "$FORMAT" = coverage ]; then
    # shellcheck source=tools/find_python.sh
    . tools/find_python.sh
    PY="$(find_python)" || die "Python 3.10 or newer is needed."
    "$PY" tools/coverage_report.py "$RESULT" || die "no coverage report made, see above."
    finish
    exit 0
fi

# Find the strictdoc command in a Python environment (Windows or Linux/macOS layout).
find_strictdoc() {
    local env
    for env in myenv .venv "$HOME/strictdoc-env"; do
        for exe in "$env/Scripts/strictdoc.exe" "$env/Scripts/strictdoc" "$env/bin/strictdoc"; do
            if [ -x "$exe" ]; then echo "$exe"; return 0; fi
        done
    done
    return 1
}

if ! STRICTDOC="$(find_strictdoc)"; then
    echo "No Python environment with StrictDoc found. Creating .venv ..."
    if command -v py >/dev/null 2>&1; then PY=(py -3)
    elif command -v python3 >/dev/null 2>&1; then PY=(python3)
    elif command -v python >/dev/null 2>&1; then PY=(python)
    else die "Python 3.10 or newer is needed. Install it and run this script again."
    fi
    "${PY[@]}" -m venv .venv
    if [ -x .venv/Scripts/python.exe ]; then VPY=.venv/Scripts/python.exe; else VPY=.venv/bin/python; fi
    "$VPY" -m pip install -r requirements.txt
    STRICTDOC="$(find_strictdoc)" || die "StrictDoc was not installed into .venv."
fi

# StrictDoc starts helper tools (such as html2pdf4doc for PDF) by name,
# so the environment's folder must be on PATH, as if it were activated.
ENV_BIN="$(cd "$(dirname "$STRICTDOC")" && pwd)"
export PATH="$ENV_BIN:$PATH"

echo "Using $STRICTDOC"
echo "Exporting '$FORMAT' report to $OUT_DIR/ ..."
"$STRICTDOC" export . --formats="$SD_FORMAT" --output-dir "$OUT_DIR"

finish
