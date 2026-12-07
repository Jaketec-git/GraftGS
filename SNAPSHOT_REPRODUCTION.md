# GraftGS — reproducible visual refinement snapshot

This repository prepares **GraftGS-Visual-20261130-v4**: 18 scene-specific parents and 54 native terminal models, covering Inpaint360 (11 scenes) and 360-USID (7 scenes). The public runtime reconstructs the exact saved models, renders their frozen cameras, and runs the final 1,000-update refinement stage.

**Release status:** the code has been tested against the experiment server. Model/input download links are not published yet. A plain clone currently contains code, configurations and checksums, not the external model assets. See [REPRODUCING.md](REPRODUCING.md) for the exact supported scope and remaining release requirements.

| Variant | Updates from the complete Current parent |
| --- | --- |
| Current | Zero; the complete accumulated parent |
| ColorFit | 1,000; selected completion DC colors |
| MaterialFit | 1,000; colors, bounded tangent scales and opacity |
| SurfaceCapacity | 1,000; colors and additional thin surface-supported Gaussians |

Every arm starts independently from Current. One terminal is used across a scene's views. There is no per-view checkpoint selection or automatic best variant.

This snapshot is **not the original E1 + DGH500 paper baseline**. Its historical scene parents differ, and some S12/S13 parents used PP teachers. The last refinement stage uses no test GT RGB and no new image PP. These histories remain part of the model provenance.

## Environment

The tested GPU environment is Linux, Python 3.9.19, CUDA toolkit 11.8, PyTorch 2.0.0+cu118 and torchvision 0.15.1+cu118. The native rasterizer is the version bundled in GPGS commit `c166832667d9478493b3021e6f0ef10a52036d28`.

Use an isolated environment. Do not replace an existing experiment environment:

```bash
python -m pip install torch==2.0.0+cu118 torchvision==0.15.1+cu118 --index-url https://download.pytorch.org/whl/cu118
python -m pip install -r requirements-runtime.txt
git clone --filter=blob:none --no-checkout https://github.com/yongjoon99/GPGS.git vendor/GPGS
git -C vendor/GPGS sparse-checkout init --cone
git -C vendor/GPGS sparse-checkout set submodules/diff-gaussian-rasterization
git -C vendor/GPGS checkout --detach c166832667d9478493b3021e6f0ef10a52036d28
python tools/verify_backend.py vendor/GPGS
CUDA_HOME=/usr/local/cuda-11.8 TORCH_CUDA_ARCH_LIST="8.9" MAX_JOBS=1 python -m pip install --no-build-isolation ./vendor/GPGS/submodules/diff-gaussian-rasterization
```

Run commands from the cloned checkout, or supply `--catalog-root /path/to/checkout`. A wheel contains Python code only; it does not bundle model/configuration assets. `TORCH_CUDA_ARCH_LIST=8.9` is the tested RTX 4090 target; use the compute capability of your allocated hardware for other GPUs.

The rendering/refinement runtime does not need the historical appearance network, Point-MAE, simple-knn, COLMAP Python loader, viewer, or topology-training hooks. The CUDA rasterizer is reused, not reimplemented. Upstream notices and the recorded license are in [THIRD_PARTY.md](THIRD_PARTY.md).

## Assets and reconstruction

Obtain the model dependencies and permitted dataset inputs listed in `models/assets.lock.json` and `models/inputs.lock.json`. Files can be stored under their SHA256 in one asset directory or resolved through a private SHA256-to-file-path JSON map. Relative paths in a map are relative to the map file itself. Never commit that map.

```bash
python -m graftgs list
python -m graftgs --asset-dir /path/to/assets doctor --check-assets
python -m graftgs --asset-dir /path/to/assets reconstruct --scene i360_bag --variant ColorFit --receipt outputs/bag_reconstruction.json
```

CPU reconstruction alone needs `requirements-reconstruction.txt`; it does not import torch or initialize a GPU. Every asset read is hash-checked, and the seven final FP32 fields must match the catalog. Checks remain active under `python -O`. Missing files never trigger a fallback to an older checkpoint.

## Native rendering

Select a GPU allocated to you. The guard checks exclusivity for 60 seconds, a 5 GiB disk floor, current-boot Xid messages, 80/70 °C pause/resume and 85 °C sustained for 10 seconds. It only signals its own verified child process group.

```bash
python tools/run_guarded.py --gpu 0 --log-dir outputs/bag_render_guard -- \
  python -m graftgs --asset-dir /path/to/assets render \
  --scene i360_bag --variant ColorFit --camera display --output outputs/bag_native
```

`display` renders the three fixed inspection cameras. An explicit camera ID renders one view; `all-test` renders the frozen evaluation list. The catalog contains 414 Inpaint360 and 230 USID evaluation poses. Images use the recorded resolution, normal SH degree 3, black background and kernel size 0. No PP, exposure adjustment or crop is applied. RGB8 uses clamp to [0,1], multiply by 255 and round half up.

## Final-stage refinement

```bash
python tools/run_guarded.py --gpu 0 --log-dir outputs/bag_fit_guard -- \
  python -m graftgs --asset-dir /path/to/assets refine \
  --scene i360_bag --variant all --output outputs/bag_refinement
```

This runs three independent 1,000-update arms from the complete registered parent, with seed 0, cleared Adam state, the original eight-camera round-robin schedule and one legal reference render per step. Training inputs, N identities, protected points, bounds and loss weights are frozen in `configs/refinement_inputs.json`; the scientific formulas are in `graftgs/refine_core.py`.

For an installation check, add `--smoke-steps 2`. This records two discarded updates per requested arm and saves no terminal model. It is not a scientific result or continuation checkpoint. Full refinement saves one compact terminal per arm, scalar logs and three native inspection images; no intermediate full PLY files or videos.

## Evaluation

The final visual round did not produce a new benchmark table. The evaluator is provided for a separately registered, consistently paired evaluation:

```bash
CUDA_VISIBLE_DEVICES=0 python -m graftgs evaluate \
  --manifest /path/to/frozen_pairs.json --alexnet /path/to/alexnet-owt-7be5be79.pth \
  --lpips-weights /path/to/alex.pth --output outputs/evaluation
```

Use the guard above for shared servers. See [EVALUATION.md](EVALUATION.md). Camera pairing, GT preprocessing and historical teacher status must be explicit. The evaluator never chooses GT by filename, substitutes missing views, silently resizes a prediction or mixes datasets into one unlabeled mean.

## Verification and source layout

- `python tools/check_release.py`: source, catalog, archive fingerprints and private-data checks.
- `PYTHONPATH=. python tests/test_invariants.py`: CPU regression tests.
- `graftgs/`: portable runtime; no experiment-machine paths.
- `reference_implementation/` and `graftgs_snapshot/`: untouched historical code for comparison; not imported by the runtime.
- `provenance/`: model/source identities and validation evidence.

See [AUDIT.md](AUDIT.md) for observed fixes, tests and limits. Neither dataset images nor large models are included in Git. Existing formal results and original experiments remain unchanged.
