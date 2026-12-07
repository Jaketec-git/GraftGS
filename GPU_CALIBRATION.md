# Optional GPU calibration backend

This backend is included for inspection and further validation. It is **not the
backend used by the completed garden_toys end-to-end run**. That run used CPU
COLMAP 3.6; its model outputs and complete audit are preserved.

The installed COLMAP executable lacked CUDA, so the original implementation ran
exhaustive matching on CPU. This was an engineering bottleneck, not an algorithmic
requirement. The optional route keeps COLMAP 3.6 CPU feature extraction and mapping,
and uses pinned PyCOLMAP-CUDA 4.2.1 for exhaustive GPU matching.

## What was measured

A new isolated Python 3.10 environment imported the CUDA backend successfully.
One pair of real training images was matched in 0.049 s with 6,904 geometric
inliers. All 116 input feature records retained their SHA signature. The GPU guard
passed, with 38 C maximum and no pauses. This timing is for **one pair**, not for
the entire 6,670-pair calibration, and is not an end-to-end speedup measurement.
The first preparatory probe copied already committed CPU matches and failed its
one-pair count assertion; its results were retained, and the corrected probe used
a new copy with empty match tables. Neither probe updated a scene model.

Full GPU matching, mapping, and training with those new cameras have not been
claimed as passed. Do not substitute this route into an already frozen run or
silently compare its camera solution against CPU-derived terminals.

## Separate installation and invocation

```bash
taskset -c 0,1 bash tools/install_calibration_env.sh /path/to/python3.10 /path/to/new/calibration-env
# Use a new scene run prepared by the README, before any calibration or training.
taskset -c 0,1 python tools/run_guarded.py \
  --gpu 0 --log-dir /path/to/new/calibration_guard -- \
  python -m graftgs.calibration_gpu --run /path/to/new/scene_run \
  --calibration-python /path/to/new/calibration-env/bin/python
```

The training environment remains Python 3.9/CUDA 11.8. The calibration packages
are isolated; installation does not change the system driver or another environment.
Matching/verification defaults are pinned to package version 4.2.1 and saved in
`calibration_gpu/matching_options.json`. Every declared training view must still
be reconstructed; missing views cause failure, with no old-camera fallback.
