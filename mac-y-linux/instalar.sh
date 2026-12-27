#!/bin/sh
set -e
cd "$(dirname "$0")/.."
command -v python3.12 >/dev/null || { echo "Falta Python 3.12: https://www.python.org/downloads/"; exit 1; }
[ -d .venv ] || python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -c versiones.txt
.venv/bin/python comprobar.py
echo "Instalación terminada. Para usarla: sh mac-y-linux/abrir.sh"
