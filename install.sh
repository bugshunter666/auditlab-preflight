#!/usr/bin/env bash
# Install the pre-flight build into ./.venv, and nothing else.
#
# Requires: python3 (3.9 or newer). No network, no compiler, no chain.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
venv="$here/.venv"

python=""
for candidate in python3.13 python3.12 python3.11 python3.10 python3.9 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
        python="$candidate"
        break
    fi
done

if [ -z "$python" ]; then
    echo "install: no python3 found on PATH. Install Python 3.9 or newer first." >&2
    exit 2
fi

version="$("$python" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
case "$version" in
    3.9|3.10|3.11|3.12|3.13) ;;
    *) echo "install: Python $version is not supported. This build needs 3.9 to 3.13." >&2; exit 2 ;;
esac

echo "install: using $python (Python $version)"
"$python" -m venv "$venv"
"$venv/bin/python" -m pip install --quiet --upgrade pip
"$venv/bin/python" -m pip install --quiet -e "$here"

echo "install: done"
"$venv/bin/auditlab-preflight" --version
echo
echo "Add it to this shell with:"
echo "  export PATH=\"$venv/bin:\$PATH\""
