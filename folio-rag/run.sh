#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 index.py
python3 previews.py
python3 evaluate.py
exec python3 serve.py
