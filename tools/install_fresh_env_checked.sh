#!/usr/bin/env bash
set -euo pipefail
# New preflight only; the executed/validated installer stays byte-identical.
BASE_PYTHON="${1:?Pass a Python 3.9 executable}"
ENV_DIR="${2:?Pass a new environment directory}"
MODE="${3:-install}"
[[ "$MODE" == install || "$MODE" == --verify-only ]] || { echo 'Unknown mode'; exit 2; }
test ! -e "$ENV_DIR" || { echo 'Environment already exists; nothing changed.'; exit 1; }
test -f tools/install_fresh_env.sh || { echo 'Run from the repository root.'; exit 1; }
export KNN_CUDA_WHEEL="${KNN_CUDA_WHEEL:-$PWD/third_party/knn-cuda/KNN_CUDA-0.2-py3-none-any.whl}"
"$BASE_PYTHON" - "$KNN_CUDA_WHEEL" <<'PY'
import hashlib,sys
from pathlib import Path
p=Path(sys.argv[1])
if not p.is_file():
    raise SystemExit('Missing validated KNN_CUDA wheel. The original download URL is unavailable. See third_party/knn-cuda/NOTICE.md; do not substitute an unverified wheel.')
if hashlib.sha256(p.read_bytes()).hexdigest()!='fd8cc8c8eae5f397f903ad85d9565c5a27a544362433328380ee7ccd998b3a08':
    raise SystemExit('KNN_CUDA 0.2 wheel SHA256 mismatch; environment not created')
if sys.version_info[:2]!=(3,9):
    raise SystemExit('Python 3.9 is required')
print('Validated KNN_CUDA wheel identity and Python version; no environment created')
PY
if [[ "$MODE" == --verify-only ]]; then exit 0; fi
exec bash tools/install_fresh_env.sh "$BASE_PYTHON" "$ENV_DIR"
