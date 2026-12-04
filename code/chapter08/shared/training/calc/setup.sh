#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mode="${1:---gpu}"
case "$mode" in
  --prepare|--gpu) ;;
  *) echo 'Usage: bash setup.sh [--prepare|--gpu]' >&2; exit 2 ;;
esac
if [[ "$(uname -s)" != Linux ]]; then echo 'Use the Linux AutoDL instance.'; exit 1; fi
if [[ ! -x .venv/bin/python ]]; then uv venv --python 3.12 .venv; fi
uv pip install --python .venv/bin/python -r requirements.txt
uv pip install --python .venv/bin/python --no-deps -e upstream/agent-lightning
export UV_CONSTRAINT="$PWD/training-constraints.txt"
mkdir -p runs
if [[ "$mode" == --prepare ]]; then
  # Run the official wheel/toolchain stages; leave its source build for a host
  # with enough CPU and RAM. Never edit the pinned upstream script in place.
  partial=$(mktemp)
  trap 'rm -f "$partial"' EXIT
  .venv/bin/python - "$partial" <<'PY'
from pathlib import Path
import sys
source = Path('upstream/agent-lightning/scripts/setup_verl.sh').read_text()
marker = 'FLASH_ATTENTION_FORCE_BUILD=TRUE uv pip install'
if source.count(marker) != 1:
    raise RuntimeError('Official installation stages changed; inspect the source')
Path(sys.argv[1]).write_text(source.split(marker)[0])
PY
  UV_NO_BUILD=1 bash "$partial" 0.7.1 cu130 "$PWD/.venv"
  uv pip install --python .venv/bin/python -r training-constraints.txt
  uv pip check --python .venv/bin/python
  .venv/bin/python -c 'import torch, agentlightning, datasets, transformers, peft; print("CPU imports passed; GPU acceptance remains pending")'
  uv pip freeze --python .venv/bin/python > runs/installed-prepared-requirements.txt
  echo 'Python dependencies and CUDA toolchain installed. FlashAttention compilation and GPU acceptance remain pending.'
  exit 0
fi
driver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n 1)
if (( ${driver%%.*} < 580 )); then
  echo 'This cu130 profile requires an R580+ host driver. Select a matching instance/image first.'
  exit 1
fi
export MAX_JOBS="${MAX_JOBS:-4}"
# Query the actual card instead of compiling only for A100 (SM 8.0).
if [[ -z "${TORCH_CUDA_ARCH_LIST:-}" ]]; then
  TORCH_CUDA_ARCH_LIST=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -n 1 | tr -d ' ')
  if [[ ! "$TORCH_CUDA_ARCH_LIST" =~ ^[0-9]+\.[0-9]+$ ]]; then
    echo 'Cannot detect GPU architecture; set TORCH_CUDA_ARCH_LIST from the actual card.' >&2
    exit 1
  fi
fi
export TORCH_CUDA_ARCH_LIST
bash upstream/agent-lightning/scripts/setup_verl.sh 0.7.1 cu130 "$PWD/.venv"
uv pip install --python .venv/bin/python -r training-constraints.txt
uv pip check --python .venv/bin/python
uv pip freeze --python .venv/bin/python > runs/installed-gpu-requirements.txt
.venv/bin/python preflight.py
