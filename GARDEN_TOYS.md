# Reproduce the fixed garden_toys example

This walkthrough uses the exact **116 training views, corrected masks and clean training reference** registered for the completed `E1_DGH_Visual-v1` raw-input validation. It estimates new cameras and trains from raw inputs. The repository includes the masks, ordered splits, checksums, fixed configuration and existing execution evidence. Original photographs and generic pretrained weights come from their original providers.

The completed validation produced four terminal states and passed 12 native-render reload checks. These are existing results, not a new run performed for this input release. The historical garden_toys model on the project page has a different camera/parent history; this fresh example does not promise identical pixels to that model.

## 1. Get the current source and install the environment

```bash
git clone --depth 1 --single-branch --branch main https://github.com/Jaketec-git/GraftGS.git
cd GraftGS
```

Use the [complete installation instructions](FRESH_REPRODUCTION.md#1-install-in-a-new-environment): Linux x86-64, Python 3.9, CUDA toolkit 11.8, COLMAP 3.6, `nvcc`, a C++ compiler, `strace` and `taskset`. Run `tools/install_fresh_env_checked.sh` in a new environment, activate it, and complete its CPU/import checks. The installer pins the tested scientific environment and native extensions. The measured GPU was an RTX 4090 (24 GB). Select a GPU and CPU cores allocated to you; the examples below use GPU 0 and CPU cores 0,1.

Run every following command from the repository root with that environment active:

```bash
export PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MAX_JOBS=1
export GRAFTGS_INPUTS="$PWD/validation/reproduction_inputs_v1"

# Checks only the included masks; no dataset download or GPU is needed.
python "$GRAFTGS_INPUTS/tools/verify_inputs.py" --masks-only
```

Expected output includes `"complete": true`, `"masks_checked": 116`, and `"RGB_checked": 0`.

Use the current `main` source checkout for this guide. The older native-model release tag predates these input additions; its model downloads remain valid. [The input bundle](validation/reproduction_inputs_v1/README.md) records compatibility with the verified 851-file scientific implementation.

## 2. Acquire and verify the original photographs

Download **inpaint360.zip** through the [official dataset archive](https://drive.google.com/file/d/1YLpop12JRbzglJfx0FUFUZ2GLaBfZX_x/view) linked by the [Inpaint360GS download script](https://github.com/dfki-av/Inpaint360GS/blob/main/scripts/download_inpaint360gs_dataset.sh). Extract it to a data directory. `others.zip` is not needed. Preserve filenames, image encoding and directory structure.

Set these paths for your machine. The dataset root must directly contain `garden_toys/images`; it is not the `images` directory itself. Keep weights and new run outputs outside the source checkout.

```bash
export GRAFTGS_DATASET_ROOT=/path/to/data/inpaint360
export GRAFTGS_WEIGHTS_ROOT=/path/to/weights
export GRAFTGS_RUN_ROOT=/path/to/new/runs

python "$GRAFTGS_INPUTS/tools/verify_inputs.py" \
  --dataset-root "$GRAFTGS_DATASET_ROOT"
```

Expected output: `"complete": true`, `"masks_checked": 116`, `"RGB_checked": 116`, `"updated_files": 0`. The verifier compares file sizes, SHA256 and image dimensions. It also checks that masks are single-channel binary images. It does not alter mismatching files. An error means the downloaded bytes do not match the registered inputs; do not resize or re-encode images to bypass it.

| Input | Exact example |
| --- | --- |
| Training RGB | 116 ordered filenames in `garden_toys_fresh/train.txt`; 2933 × 1905 |
| Corrected masks | 116 PNGs in `public_inputs/garden_toys_corrected_masks`; 1466 × 952 |
| Mask meaning | `white_remove`: 255 removes, 0 retains; `mask_resolution: 2` |
| Clean reference | `garden_toys/images/test_IMG_2367.JPG`, training-list entry 116 |
| Reference camera | `test_IMG_2367`; already aligned to that training image |
| Separately registered test list | 25 names in `garden_toys_fresh/test.txt` |
| Fixed inspection cameras | `IMG_2252`, `IMG_2309`, `IMG_2366` |

The clean reference is the exact official RGB file identified in the manifest; do not generate or select a substitute. Despite its `test_` prefix, it is explicitly a training reference and is excluded from the 25-name test list. The completed fresh run calibrated and trained the 116 training views only; those 25 separate test cameras were not freshly calibrated or evaluated. The upstream archive version/checksum was not retained, so the supplied per-file identities determine whether a download matches.

## 3. Download the generic pretrained weights

```bash
mkdir -p "$GRAFTGS_WEIGHTS_ROOT"
curl -L --fail https://github.com/Pang-Yatian/Point-MAE/releases/download/main/pretrain.pth \
  -o "$GRAFTGS_WEIGHTS_ROOT/pretrain.pth"
curl -L --fail https://download.pytorch.org/models/vgg19-dcbb9e9d.pth \
  -o "$GRAFTGS_WEIGHTS_ROOT/vgg19-dcbb9e9d.pth"
```

Existing identical copies can be reused. The source's `configs/fresh_dependencies.json` and the bundle's `garden_toys_fresh/config/fresh_dependencies.json` pin the same identities:

| File | Bytes | SHA256 |
| --- | ---: | --- |
| `pretrain.pth` | 348288755 | `27ded932bb0a2625d5a8eb006df199b2578598c774aee6d86b985300b6a5fd20` |
| `vgg19-dcbb9e9d.pth` | 574673361 | `dcbb9e9dad569fff7a846263a77324fc34978fea2bfb039c012d710e1776ae44` |

The `prepare` command below verifies these files before accepting a run. Neither weight is a historical scene checkpoint.

## 4. Bind paths without changing the fixed configuration

This snippet changes only the five filesystem paths. It retains the exact ordered training list, reference camera, resolutions, polarity, seeds and inspection cameras. It refuses to overwrite an existing private configuration.

```bash
mkdir -p "$GRAFTGS_RUN_ROOT"
python - <<'PY'
import json
import os
from pathlib import Path

bundle = Path(os.environ["GRAFTGS_INPUTS"]).resolve()
dataset = Path(os.environ["GRAFTGS_DATASET_ROOT"]).resolve()
weights = Path(os.environ["GRAFTGS_WEIGHTS_ROOT"]).resolve()
output = Path(os.environ["GRAFTGS_RUN_ROOT"]).resolve() / "garden_toys.private.json"
config = json.loads((bundle / "garden_toys_fresh/scene.json").read_text(encoding="utf-8"))
config["images_dir"] = str(dataset / "garden_toys/images")
config["masks_dir"] = str(bundle / "public_inputs/garden_toys_corrected_masks")
config["reference"]["path"] = str(dataset / "garden_toys/images/test_IMG_2367.JPG")
config["dependencies"]["pointmae"] = str(weights / "pretrain.pth")
config["dependencies"]["vgg19"] = str(weights / "vgg19-dcbb9e9d.pth")
with output.open("x", encoding="utf-8") as stream:
    json.dump(config, stream, indent=2)
    stream.write("\n")
print(output)
PY

python -m graftgs.fresh prepare \
  --config "$GRAFTGS_RUN_ROOT/garden_toys.private.json" \
  --output "$GRAFTGS_RUN_ROOT/garden_toys"
```

The run directory `garden_toys` must be new. Preparation checks inputs/reference/weights, makes isolated working copies and records the protocol. It does not accept a historical PLY or an old COLMAP solution as fresh input. The declared mask size is intentional; do not upscale masks or threshold new values into them.

## 5. Calibrate and run the complete pipeline

```bash
# Fully validated calibration route: CPU COLMAP from the training images.
CUDA_VISIBLE_DEVICES= taskset -c 0,1 python -m graftgs.fresh calibrate \
  --run "$GRAFTGS_RUN_ROOT/garden_toys"

taskset -c 0,1 python tools/run_guarded.py \
  --gpu 0 --log-dir "$GRAFTGS_RUN_ROOT/garden_toys_gpu_guard" -- \
  python -m graftgs.fresh run --run "$GRAFTGS_RUN_ROOT/garden_toys"
```

The measured CPU calibration took about **23 h 29 min**. The guarded GPU pipeline, verification and audit took about **62 min**, including temperature pauses. These are observations from the completed validation, not timing guarantees. The [optional GPU-calibration route](GPU_CALIBRATION.md) has only a one-pair compatibility check. Reserve storage for training intermediates; the guard's 5 GiB free-space floor is an emergency stop threshold, not the total storage requirement.

`run` executes initial reconstruction (30,000 loss evaluations), object deletion (300 updates), depth export and Point-MAE completion, projection refinement (201 epochs), E1 (3,000 loss evaluations), DGH (500 updates), three independent visual arms (1,000 updates each), and independent reconstruction/native-render verification and dependency audit. Exact update/save conventions, seeds and protections are in [the full stage table](FRESH_REPRODUCTION.md#4-estimate-cameras-then-run-the-complete-pipeline). No automatic best arm is selected.

## 6. Inspect completion and outputs

Check these files inside `$GRAFTGS_RUN_ROOT/garden_toys`:

| File/directory | Meaning |
| --- | --- |
| `run.json`, `science_lock.json` | Exact input identities and source/config lock for your run |
| `calibration/camera_check.json` | Registration of every declared training view |
| `receipts/`, `stages/` | Per-stage completion, output identities, logs and commands |
| `e1/`, `dgh/`, `graphs/`, `visual/` | Newly trained base, color delta, surface graph and independent visual arms |
| `verify/complete.json` | Independent terminal reconstruction/native-render checks |
| `audit/complete.json`, `audit/model_reads.json` | Stage input/source audit and actual model-array reads |

Preserve the run's E1 model and metadata with its compact terminals; the compact files are not self-contained PLYs. See [output layout and resume instructions](FRESH_REPRODUCTION.md#5-inspect-outputs-and-provenance) if a run is interrupted. Inspect failures before attempting a documented continuation; successful-stage identities must not be silently replaced.

Existing public evidence lives in [validation/reproduction_inputs_v1/evidence_public](validation/reproduction_inputs_v1/evidence_public). Fixed inspection renders are not a benchmark evaluation, and visible seams or stretched fragments may remain. This release performs no new training or evaluation and does not claim all 11 historical gallery models have been retrained from raw images.
