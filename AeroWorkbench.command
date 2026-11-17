#!/bin/zsh
set -e
task_directory="${0:A:h}"
export PYTHONDONTWRITEBYTECODE=1
exec "$task_directory/.venv/bin/python" -B "$task_directory/scripts/open_workspace.py" "$@"
