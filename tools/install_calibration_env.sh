#!/usr/bin/env bash
# Separate Python/CUDA runtime for GPU COLMAP; does not modify the training env.
set -euo pipefail
if [ "$#" -ne 2 ]; then echo 'Usage: install_calibration_env.sh /path/python3.10 /new/calibration-env' >&2; exit 2; fi
PYTHON="$1"
DEST="$2"
if [ -e "$DEST" ]; then echo 'Destination exists; inspect rather than overwrite.' >&2; exit 2; fi
"$PYTHON" -c 'import sys; assert sys.version_info[:2] == (3,10), sys.version'
"$PYTHON" -m venv "$DEST"
"$DEST/bin/python" -m pip install 'pip==25.3'
"$DEST/bin/python" -m pip install 'pycolmap-cuda12==4.2.1' 'numpy==1.26.4' \
  'cuda-toolkit==12.9.2.0' 'nvidia-cuda-runtime-cu12==12.9.79' 'nvidia-curand-cu12==10.3.10.19'
"$DEST/bin/python" -m pip check
"$DEST/bin/python" -m pip freeze > "$DEST/requirements.installed.txt"
"$DEST/bin/python" -c 'import pycolmap; assert pycolmap.__version__ == "4.2.1" and pycolmap.has_cuda; print(pycolmap.__version__, pycolmap.__file__)'
