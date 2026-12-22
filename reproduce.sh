#!/usr/bin/env bash
set -euo pipefail
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
uv_cache_dir="$repo_root/.cache/uv"
export UV_CACHE_DIR="$uv_cache_dir"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is required; install uv, then rerun bash reproduce.sh" >&2
  exit 1
fi
if [[ ! -x "$repo_root/.venv/bin/python" ]]; then
  uv venv "$repo_root/.venv" --python 3.12
fi
uv pip install --python "$repo_root/.venv/bin/python" -r "$repo_root/requirements.txt"
uv pip check --python "$repo_root/.venv/bin/python"
"$repo_root/.venv/bin/python" "$repo_root/src/acquire_dataset.py"
"$repo_root/.venv/bin/python" "$repo_root/src/run_experiment.py"
"$repo_root/.venv/bin/python" "$repo_root/src/finalize_validation.py"
