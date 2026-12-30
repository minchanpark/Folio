#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then uv venv --python 3.13; fi
uv pip install --python .venv/bin/python numpy==2.5.5
for task in models corpus vectors baseline cross_base infer neighbors transfer verify score; do
  echo "== $task"
  .venv/bin/python "$task.py"
done
