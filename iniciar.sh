#!/bin/sh
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if ! python3 -c 'import sys; assert sys.version_info >= (3,10)' 2>/dev/null; then
    echo "Instala Python 3.10 o posterior." >&2
    exit 1
fi
if [ "$#" -eq 0 ] && ! python3 -c 'import tkinter' 2>/dev/null; then
    echo "Instala Tkinter. En Debian o Ubuntu ejecuta sudo apt install python3-tk" >&2
    exit 1
fi
py=python3
if ! python3 -c 'import fitz, tkinterdnd2; assert tuple(map(int,fitz.VersionBind.split(".")[:2])) >= (1,24)' 2>/dev/null; then
    envdir="$base/.venv"
    py="$envdir/bin/python"
    if [ ! -x "$py" ]; then
        python3 -m venv "$envdir" || { echo "Comprueba que tienes python3-venv y permisos de escritura." >&2; exit 1; }
    fi
    if ! "$py" -c 'import tkinterdnd2' 2>/dev/null; then
        "$py" -m pip install 'tkinterdnd2>=0.4.2,<0.5'
    fi
    if ! "$py" -c 'import pymupdf' 2>/dev/null; then
        "$py" -m pip install 'PyMuPDF==1.26.6'
    fi
fi
exec "$py" "$base/apuntes.py" "$@"
