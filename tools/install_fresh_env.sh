#!/usr/bin/env bash
set -euo pipefail
# Run from this repository; creates an isolated environment, never updates another.
BASE_PYTHON="${1:?Pass a Python 3.9 executable}"
ENV_DIR="${2:?Pass a new environment directory}"
test ! -e "$ENV_DIR" || { echo 'Environment already exists; inspect its install log.'; exit 1; }
test -f requirements-fresh.txt
test -f vendor/rasterizer/third_party/glm/glm/glm.hpp || { echo 'Incomplete rasterizer source: missing GLM headers.'; exit 1; }
"$BASE_PYTHON" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3,9) else "Python 3.9 is required")'
"$BASE_PYTHON" -m venv --copies "$ENV_DIR"
PY="$ENV_DIR/bin/python"
export PATH="$ENV_DIR/bin:$PATH"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MAX_JOBS=1
export CUDA_HOME="${CUDA_HOME:-/usr/local/cuda-11.8}"
export TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST:-8.9}"
"$PY" -m pip install --index-url https://pypi.org/simple 'pip==25.3' 'setuptools==80.9.0' 'wheel==0.45.1'
"$PY" -m pip install --index-url https://download.pytorch.org/whl/cu118 'torch==2.0.0+cu118' 'torchvision==0.15.1+cu118'
"$PY" -m pip install --index-url https://pypi.org/simple -c requirements-fresh-lock.txt -r requirements-fresh.txt
"$PY" -m pip install --no-build-isolation --no-deps ./vendor/rasterizer ./vendor/simple_knn ./vendor/pointnet2 ./vendor/scene_pipeline/Point-MAE/extensions/chamfer_dist
KNN_CUDA_WHEEL="${KNN_CUDA_WHEEL:-$PWD/third_party/knn-cuda/KNN_CUDA-0.2-py3-none-any.whl}"
if [[ -f "$KNN_CUDA_WHEEL" ]]; then
  "$PY" - "$KNN_CUDA_WHEEL" <<'PY'
import hashlib,sys
from pathlib import Path
p=Path(sys.argv[1])
if hashlib.sha256(p.read_bytes()).hexdigest()!='fd8cc8c8eae5f397f903ad85d9565c5a27a544362433328380ee7ccd998b3a08':
    raise SystemExit('KNN_CUDA 0.2 wheel SHA256 mismatch')
PY
  "$PY" -m pip install --no-build-isolation --no-deps "$KNN_CUDA_WHEEL"
else
  "$PY" -m pip install --no-build-isolation --no-deps 'https://github.com/unlimblue/KNN_CUDA/releases/download/0.2/KNN_CUDA-0.2-py3-none-any.whl#sha256=fd8cc8c8eae5f397f903ad85d9565c5a27a544362433328380ee7ccd998b3a08'
fi
"$PY" -m pip check
"$PY" -m pip freeze > "$ENV_DIR/requirements.installed.txt"
"$PY" -c 'import sys; sys.exit("Expected an isolated environment") if sys.base_prefix == sys.prefix else None; import torch,numpy,cv2,open3d,pointnet2_ops,chamfer,diff_gaussian_rasterization,simple_knn._C; print(sys.executable); print(torch.__version__)'
