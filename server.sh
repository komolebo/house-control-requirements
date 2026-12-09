#!/usr/bin/env bash
# Start the StrictDoc web server to view and edit the requirements.
# Run ./server.sh --help for the options.
set -euo pipefail

cd "$(dirname "$0")"

PORT=5111
OPEN=0
WATCH=1
HOST=127.0.0.1

usage() {
    cat <<'EOF'
Usage: ./server.sh [options]

Start the StrictDoc web server for the requirements/ folder.
Press Ctrl+C to stop it. Open pages reload by themselves when a
file changes on disk (unless --no-watch is given).

Options:
  -p, --port PORT   Port to listen on (default: 5111)
      --open        Open the server in the browser once it starts
      --no-watch    Do not reload the pages when files change on disk
      --lan         Also accept connections from other devices on the home
                    network (for example an iPad); prints the address to open.
                    Anyone on that network can then view and edit.
  -h, --help        Show this help

The Python environment is taken from myenv/, .venv/ or ~/strictdoc-env/,
whichever exists first. If none exists, .venv/ is created and the packages
in requirements.txt are installed into it.
EOF
}

die() { echo "Error: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case "$1" in
        -p|--port) [ $# -ge 2 ] || die "$1 needs a value"; PORT="$2"; shift 2 ;;
        --open) OPEN=1; shift ;;
        --no-watch) WATCH=0; shift ;;
        --lan) HOST=0.0.0.0; shift ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; die "unknown option: $1" ;;
    esac
done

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

URL="http://127.0.0.1:$PORT"

if [ "$OPEN" -eq 1 ]; then
    # Open the browser once the server answers, while the server runs below.
    (
        for _ in $(seq 60); do
            if curl -s -o /dev/null "$URL"; then
                if command -v cygpath >/dev/null 2>&1; then cmd.exe //c start "" "$URL"
                elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL"
                elif command -v open >/dev/null 2>&1; then open "$URL"
                fi
                exit 0
            fi
            sleep 1
        done
    ) &
fi

echo "Using $STRICTDOC"
echo "Starting StrictDoc server at $URL (Ctrl+C to stop) ..."
if [ "$HOST" = "0.0.0.0" ]; then
    # Show the PC's addresses on the home network, for opening on another device.
    if command -v ipconfig >/dev/null 2>&1; then
        IPS="$(ipconfig | grep -i 'IPv4' | sed 's/.*: *//' | tr -d '\r')"
    elif command -v hostname >/dev/null 2>&1; then
        IPS="$(hostname -I 2>/dev/null || true)"
    else
        IPS=""
    fi
    echo "Network access is on: anyone on this network can view and edit."
    if [ -n "$IPS" ]; then
        for ip in $IPS; do echo "  On the iPad, open: http://$ip:$PORT"; done
    else
        echo "  On the iPad, open: http://<this PC's IP address>:$PORT"
    fi
    echo "  If Windows Firewall asks, allow Python on private networks only."
fi
WATCH_ARGS=()
if [ "$WATCH" -eq 1 ]; then WATCH_ARGS=(--watch); fi
exec "$STRICTDOC" server . --host "$HOST" --port "$PORT" "${WATCH_ARGS[@]}"
