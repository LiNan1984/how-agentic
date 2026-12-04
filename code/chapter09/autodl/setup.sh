#!/usr/bin/env bash
# Install the training environment only; no simulator or Docker daemon.
set -euo pipefail
chapter_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ch09_python="${CH09_PYTHON:-python3.10}"
ch09_env="${CH09_ENV:-$HOME/autodl-tmp/envs/ch09-train}"
"$ch09_python" -c 'import sys; assert sys.version_info[:2] == (3,10), "Use Python 3.10 for this environment"'
command -v ffmpeg >/dev/null || { echo 'Install ffmpeg before continuing.' >&2; exit 1; }
if [[ ! -d "$ch09_env" ]]; then
  "$ch09_python" -m venv "$ch09_env"
fi
"$ch09_env/bin/python" -c 'import sys; assert sys.version_info[:2] == (3,10)'
"$ch09_env/bin/python" -m pip install -c "$chapter_dir/constraints-train.txt" torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu126
"$ch09_env/bin/python" -m pip install -r "$chapter_dir/requirements-train.txt"
"$ch09_env/bin/python" -m pip check
echo "Training Python: $ch09_env/bin/python"
