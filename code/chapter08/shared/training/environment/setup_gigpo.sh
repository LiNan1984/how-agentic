#!/usr/bin/env bash
# Create a separate environment. No training or model download is started.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
backend="$(cd "$here/.." && pwd)"
mode="${1:---plan}"
env_dir="${CH08_GIGPO_ENV:-$HOME/autodl-tmp/envs/ch08-gigpo}"
base_python="${CH08_PYTHON:-python3.12}"
case "$mode" in --plan|--install|--check) ;; *) echo 'Use --plan, --install or --check' >&2; exit 2;; esac
if [[ "$mode" == --plan ]]; then
  printf 'Environment: %s\nPython: %s\nDependencies: %s\nLocal training source: %s\n' "$env_dir" "$base_python" "$here/requirements-gigpo.txt" "$backend/reference/verl-agent"
  echo 'Install stages: fresh venv; CUDA 12.8 PyTorch; pinned dependencies; FlashAttention; local verl; dependency/import checks.'
  echo 'Use --install to create the environment; --check validates an existing environment.'
  exit 0
fi
if [[ "$mode" == --check ]]; then
  if "$env_dir/bin/python" -m pip --version >/dev/null 2>&1; then
    "$env_dir/bin/python" -m pip check
  else
    # Some managed environments intentionally do not contain pip.
    "$base_python" -m pip --python "$env_dir/bin/python" check
  fi
  exec "$env_dir/bin/python" "$here/check_gigpo.py"
fi
[[ "$(uname -s)" == Linux ]] || { echo 'Use Linux.' >&2; exit 1; }
"$base_python" -c 'import sys; assert sys.version_info[:2] == (3, 12), "Use Python 3.12"'
[[ ! -e "$env_dir" ]] || { echo 'Environment already exists. Use --check, or choose a new CH08_GIGPO_ENV.' >&2; exit 1; }
command -v nvidia-smi >/dev/null || { echo 'An NVIDIA driver is required.' >&2; exit 1; }
command -v nvcc >/dev/null || { echo 'Expose your CUDA toolkit nvcc on PATH for a possible FlashAttention source build.' >&2; exit 1; }
"$base_python" -m venv "$env_dir"
py="$env_dir/bin/python"
"$py" -m pip install -c "$here/requirements-gigpo.txt" 'setuptools==79.0.1' 'wheel>=0.45,<0.46' packaging==25.0 ninja==1.13.2
"$py" -m pip install -c "$here/requirements-gigpo.txt" torch==2.8.0 torchvision==0.23.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
"$py" -m pip install -r "$here/requirements-gigpo.txt"
export MAX_JOBS="${MAX_JOBS:-4}"
"$py" -m pip install --no-build-isolation --no-deps flash-attn==2.7.4.post1
# Upstream requirements describe a different profile; use the fixed dependencies above.
"$py" -m pip install --no-build-isolation --no-deps -e "$backend/reference/verl-agent"
"$py" -m pip check
"$py" "$here/check_gigpo.py"
printf 'Ready to check resources and preview a run with: %s\n' "$py"
