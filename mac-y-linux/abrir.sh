#!/bin/sh
cd "$(dirname "$0")/.."
[ -n "$1" ] && export HEMEROTECA_DATOS="$1"
exec .venv/bin/python -m streamlit run app.py --server.port 8511
