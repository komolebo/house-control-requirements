# Sourced by index.sh and report.sh: defines find_python.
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
