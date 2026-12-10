# Train GraftGS from raw inputs

**Source profile 0.3.0 — raw-input reproduction.** Start with the installation and input configuration below. License terms and attribution are in [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).

Gaussian inpainting from **training images, binary target masks, and one externally supplied clean reference image**. The reference is registered to one declared training camera. This repository does not generate it.

The raw-input profile `E1_DGH_Visual-v1` estimates cameras and an initial point cloud from the images, trains the initial scene, deletes the masked object, completes depth, runs E1 and DGH500, and runs the three fixed visual-refinement arms. **It does not take an old scene PLY, a historical terminal checkpoint, or old Gaussian point indices as input.** Generic Point-MAE and VGG19 pretrained weights are required.

**One complete raw-input validation has passed:** Inpaint360 `garden_toys`, 116 newly calibrated training views, all training stages, four independent terminal reconstructions and 12 exact native-render reload checks. The executed path used CPU COLMAP calibration followed by GPU training. See [VALIDATION.md](VALIDATION.md) for measured timings, provenance and visual limitations.

This profile reruns the E1+DGH branch. The separately recorded `GraftGS-Visual-20261130-v4` snapshot has heterogeneous historical S12/S13 and adopted per-scene parents. Their reconstruction interface is documented in [SNAPSHOT_REPRODUCTION.md](SNAPSHOT_REPRODUCTION.md); those assets are **not required** by the raw-input workflow below. A fresh reconstruction is not claimed to be bitwise identical to a historical snapshot made with different cameras or parent stages.

For pretrained scene downloads and native rendering, use [NATIVE_MODELS.md](NATIVE_MODELS.md). The released gallery models and this fresh training profile have different histories.

## 1. Install in a new environment

The supported validation target is Linux x86-64, Python 3.9, CUDA toolkit 11.8, an RTX 4090 (24 GB), and COLMAP 3.6. The optional GPU-matching backend has a separate Python 3.10 environment and a narrower validation scope described below. GPU rasterization and sparse neighborhood operations reuse the included native implementations. The CPU COLMAP executable, `strace`, `taskset`, a C++ compiler, and CUDA `nvcc` must already be installed. Do not change a shared machine's drivers to run this project.

```bash
git clone --depth 1 --single-branch --branch main https://github.com/Jaketec-git/GraftGS.git
cd GraftGS
colmap -h
nvcc --version
command -v strace

export CUDA_HOME=/usr/local/cuda-11.8
export TORCH_CUDA_ARCH_LIST=8.9
taskset -c 0,1 bash tools/install_fresh_env_checked.sh /path/to/python3.9 /path/to/new/graftgs-env
source /path/to/new/graftgs-env/bin/activate
export PYTHONPATH="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MAX_JOBS=1
python -m pip check
python -m unittest discover -s tests -p 'test_*.py'

# KNN compiles a CUDA extension during this import check; no training occurs.
taskset -c 0,1 python tools/run_guarded.py \
  --gpu 0 --log-dir /path/to/new/install_guard -- \
  python tools/check_fresh_install.py --gpu-imports --output /path/to/new/install_check
```

Run from the cloned repository. The installer refuses an existing environment, pins Torch/torchvision and scientific dependencies (including tested transitive versions in `requirements-fresh-lock.txt`), compiles the vendored extensions, and writes `requirements.installed.txt`. The included unmodified KNN_CUDA 0.2 source wheel is SHA-checked before the environment is created; `KNN_CUDA_WHEEL` may point to an identical copy. The original upstream download currently returns 404. Missing/corrupt files fail early; no community replacement is silently installed. The original authorship and applicable terms are retained in `third_party/knn-cuda`. It does not modify another environment. Change the CPU affinity and compute capability only to hardware allocated to you. The demonstrated run uses two CPU cores in total and DataLoader workers 0. `pip install graftgs-visual` alone is not the complete source/runtime installation.

## 2. Provide raw inputs and generic weights

**Fixed validated example:** follow [GARDEN_TOYS.md](GARDEN_TOYS.md) for the exact 116-view garden_toys input set. The source now includes its corrected masks, exact RGB/reference identities, verification command and fixed scene template. That walkthrough replaces the generic input-layout and config-making examples in Sections 2–3 below; installation and pipeline execution are shared.

```text
my_scene/
  images/                # rectified RGB training images at a common size
  masks/                 # one binary <image_stem>.png for each training image
  reference/clean.png    # supplied clean image, aligned to one training camera
  train.txt              # one training filename per line, including the reference camera
weights/
  pretrain.pth
  vgg19-dcbb9e9d.pth
```

Use the dataset's legitimate training reference and split. `train.txt` is explicit: filenames containing `test` are not automatically assigned a training or test role. Do not include held-out GT in this list. The reference can live outside the scene directory and does not have to overwrite the original training RGB. Its pixels must already be aligned to `--reference-camera` at the raw input size. No automatic registration, inpainting, or reference substitution is performed.

Masks must be binary, with an explicit polarity and declared resolution. `white_remove` means 255 identifies the target object. Raw-resolution masks use `--mask-resolution 1`; existing masks at the training resolution use that value instead. The only supported mask conversion is the declared nearest-neighbor downsampling and, for `white_keep`, inversion into the run's private copy. Original masks remain unchanged. Nonbinary masks, EXIF rotations, inconsistent sizes, missing images and ambiguous camera IDs fail before training.

The provided calibration profile assumes rectified PINHOLE images from one shared camera. Nonrectified/distorted input requires a separately documented preprocessing/calibration profile; it must not be silently treated as rectified.

Download the generic weights from their original publishers, or point to existing copies:

```bash
mkdir -p /path/to/weights
curl -L --fail https://github.com/Pang-Yatian/Point-MAE/releases/download/main/pretrain.pth \
  -o /path/to/weights/pretrain.pth
curl -L --fail https://download.pytorch.org/models/vgg19-dcbb9e9d.pth \
  -o /path/to/weights/vgg19-dcbb9e9d.pth
```

`configs/fresh_dependencies.json` pins both SHA256 values; `prepare` checks them before accepting the run. Point-MAE is a generic pretrained point-cloud model, not a scene reconstruction. No historical GraftGS/GPGS terminal model is downloaded by this workflow.

## 3. Register the scene

For masks already at resolution 2:

```bash
python tools/make_fresh_config.py \
  --dataset Inpaint360 --scene garden_toys \
  --images /path/to/my_scene/images \
  --masks /path/to/my_scene/masks \
  --train-list /path/to/my_scene/train.txt \
  --reference /path/to/my_scene/reference/clean.png \
  --reference-camera test_IMG_2367 \
  --resolution 2 --mask-resolution 2 --mask-convention white_remove \
  --pointmae /path/to/weights/pretrain.pth \
  --vgg19 /path/to/weights/vgg19-dcbb9e9d.pth \
  --output garden_toys.private.json

mkdir -p /path/to/runs
python -m graftgs.fresh prepare \
  --config garden_toys.private.json --output /path/to/runs/garden_toys
```

Replace all paths and the scene/camera identifiers with your inputs. To reproduce the fixed validation inspection cameras exactly, use `validation/fresh_garden_toys/scene.template.json` and replace its input/weight paths; its `display_cameras` are `IMG_2252`, `IMG_2309`, `IMG_2366`. The config-maker command is the general-scene route and may choose a different final inspection camera, without changing training. An absolute path is a configuration value, not an assumed server location. Private configs are ignored by Git. `prepare` uses a new run directory, hashes the inputs/reference/generic weights, creates isolated working copies, and records the exact ordered training-camera list and protocol. No test images are read by this pipeline.

## 4. Estimate cameras, then run the complete pipeline

```bash
# This is the calibration backend used in the completed end-to-end validation.
CUDA_VISIBLE_DEVICES= taskset -c 0,1 python -m graftgs.fresh calibrate \
  --run /path/to/runs/garden_toys

taskset -c 0,1 python tools/run_guarded.py \
  --gpu 0 --log-dir /path/to/runs/garden_toys_gpu_guard -- \
  python -m graftgs.fresh run --run /path/to/runs/garden_toys
```

Replace `--gpu 0` with your allocated physical GPU or its UUID. One GPU is sufficient. The guard waits for 60 seconds of exclusive idle access, limits the child to one of the two assigned CPU cores, checks a 5 GiB disk floor and current-boot Xid logs, pauses at 80°C/resumes at 70°C, and exits after 85°C persists for 10 seconds. It has a 24-hour GPU-command wall-clock limit. It sends signals only to its verified child process group. Kernel-log read access is required; unavailable protection is an error, not a reason to silently bypass checks.

Calibration is newly computed from declared training images. The completed validation used COLMAP 3.6 without CUDA: calibration took 84,551.63 s (23 h 29 min), followed by 3,722.71 s (62 min) for the guarded GPU pipeline, verification and audit. CPU exhaustive matching is the major bottleneck. It is documented here because it is the fully measured route, not because the method requires CPU matching. An optional pinned GPU-matching route is documented in [GPU_CALIBRATION.md](GPU_CALIBRATION.md); only its isolated one-pair compatibility check has passed, so it is not labeled as an end-to-end validated backend. Every declared view must be registered in a single reconstruction. The commands stop on missing views instead of importing an old camera solution. Keep enough free disk space for necessary intermediate depth, projection and checkpoint files; 5 GiB is an emergency floor, not a size estimate for a new run.

| Stage | Fixed budget / output |
| --- | --- |
| Initial Gaussian reconstruction | 30,000 loss evaluations, 29,999 Adam updates; final save |
| Mask-based deletion | 300 mask-fitting updates, then deletion and depth export |
| Point-MAE | Last epoch 50; at most 200 inference rounds, retaining the upstream projection-coverage early exit |
| Projection refinement | 201 epochs; fixed epoch-200 checkpoint |
| E1 | 3,000 loss evaluations, 2,999 Adam updates; O/B/N and surface metadata |
| DGH | 500 updates of N's DC increment; all other fields fixed |
| Visual refinement | ColorFit, MaterialFit, SurfaceCapacity: independent 1,000-update arms |
| Verification | Independent process reconstructs and renders all four compact terminals |

These counts retain the original save/update order. Point-MAE inference retains its original internal seed 14356; the outer stage entry and the other registered optimizations use seed 0. A seed does not guarantee bitwise equality across CUDA/compiler/hardware versions. E1 surface loss is active at every E1 iteration in the retained successful implementation; its depth/normal regularization starts after iteration 500. See the explicit configuration rather than inferring behavior from a paper label.

All three visual arms start from the same **newly generated** DGH parent. They are not chained, and no automatic best arm is selected. No image PP is applied to exported RGB. Projected-target refinement is an upstream supervision stage and is disclosed separately from output-image postprocessing.

## 5. Inspect outputs and provenance

Within the run directory:

```text
run.json                    # input/reference identities, paths, camera list and budgets
science_lock.json           # scientific source/config fingerprints frozen before training
receipts/                   # stage completion and output SHA256 records
stages/                     # exact commands, stdout, resource and openat evidence
calibration/camera_check.json
e1/point_cloud/iteration_3000/point_cloud.ply
e1/surface_groups_3000.pt
dgh/color_delta.npz          # lossless DC delta plus fresh N identities
dgh/complete.json
graphs/                     # actual new model's sparse surface graph
visual/                     # compact terminals, scalar logs and native inspection PNGs
verify/complete.json        # independent field and native-render reconstruction checks
audit/complete.json         # successful-stage input/source and model-read audit
audit/model_reads.json      # resolved native model-array opens by stage
```

The compact terminals require this run's E1 PLY and metadata; preserve that dependency chain. The pipeline never uses the old snapshot catalog to fill missing files. The source lock and stage receipts refuse changed successful results. A failed stage retains its logs and partial outputs; inspect the cause before an explicitly versioned repair. Do not delete markers or rerun a successful stage to get a more favorable result.

Fixed native inspection images are for checking the pipeline. They are not new benchmark metrics. Evaluation is separate, with paired camera identities and a fixed GT preprocessing contract; see [EVALUATION.md](EVALUATION.md). The training workflow does not choose checkpoints or settings using test scores.

## Reproduction scope and notices

The release validation documents the scene, exact installation, all stage receipts, actual external model-file reads, terminal reconstruction and native RGB checks. Completing one scene validates that execution path; it does not establish that every possible dataset or historical customized parent has been rerun from raw images.

The repository retains third-party attribution and source fingerprints. The inherited research/non-commercial Gaussian-Splatting terms and other upstream notices are listed in [THIRD_PARTY.md](THIRD_PARTY.md). The 116 corrected garden_toys masks and input identities are included in Git. Dataset RGB photographs, the supplied reference image, and large weights/models remain external downloads. Do not apply a blanket MIT license to inherited code.

## Stage-by-stage execution and resume

`fresh run` runs the initial model and all subsequent stages in dependency order. After `prepare` and `calibrate`, its explicit stage order is:

1. `initial`: initial 30,000-iteration reconstruction.
2. `deletion`, `deleted_depth`, `depth_clouds`: remove the target and export depth/cloud inputs.
3. `pointmae_train`, `pointmae_infer`, `projection`: geometry completion and projection.
4. `refinement_train`, `refinement_test`, `supervision`, `visibility`: prepare fixed supervision.
5. `e1`, `dgh`, `visual`, `verify`: geometric adaptation, color harmonization, three independent visual arms, and verification.
6. Dependency/source audit, automatically invoked by `run` or `continue`.

The CLI exposes `python -m graftgs.fresh initial --run RUN` and `python -m graftgs.fresh stage STAGE --run RUN` for inspecting individual stages. Run GPU stages under the guard shown above. Prefer the single complete `run` command for the documented workflow.

To revalidate completed stage receipts and continue remaining stages after an inspected interruption:

```bash
python tools/run_guarded.py --gpu 0 --log-dir /path/to/runs/continue_guard -- \
  python -m graftgs.fresh continue --run /path/to/runs/garden_toys
```

A failed stage retains its incomplete directory. Do not delete markers or blindly retry it; inspect its log and use an explicitly documented repair or a new output. The completed `run` route is the measured validation path; individual stage commands have not been timed as a second full experiment.

## Input availability

The [reproduction input bundle](validation/reproduction_inputs_v1/README.md) includes the exact 116 corrected garden_toys masks, ordered training list, RGB/reference checksums, fixed configuration, dependency lock and existing execution evidence. [GARDEN_TOYS.md](GARDEN_TOYS.md) provides the complete acquisition-to-run walkthrough. The original photographs and the exact reference `test_IMG_2367.JPG` come from the official dataset; the verifier checks their identities before training. This reference is explicitly registered as training data and excluded from the separate 25-image test list.

The bundle also records 1,088 training/reference RGB identities and 414 registered test identities across all 11 scenes, plus their historical recipes. Historical intermediate models, teacher inputs, environments and most scene mask sets are not all distributed. See [DATA_PREPARATION.md](DATA_PREPARATION.md); these records do not establish all-scene raw-input reproduction.
