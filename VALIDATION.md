# Measured validation — 2026-12-04

The raw-input `E1_DGH_Visual-v1` route completed on Inpaint360 `garden_toys` on
2026-12-03, and its outputs, inputs and source hashes were rechecked on 2026-12-04.
The completed run uses **CPU COLMAP 3.6 calibration followed by GPU training**.
All 851 scientific files from the executed source lock remain byte-identical in
this package. The additional optional GPU calibration files did not participate
in that scientific run.

## Execution evidence

- 116 declared RGB/mask inputs; reference camera `test_IMG_2367`, supplied clean
  reference path; all other held-out test RGB excluded.
- Fresh calibration registered all 116 views and produced 89,442 sparse points.
- Initial 30,000 loss evaluations / 29,999 updates; deletion 300 mask updates;
  Point-MAE last epoch 50, maximum 200 inference rounds with the original early-exit
  rule; projection refinement 201 epochs; E1 3,000 losses / 2,999 updates;
  DGH500; ColorFit, MaterialFit and SurfaceCapacity each independently 1,000 updates.
- Four terminal reconstructions passed seven-field identity checks. Twelve native
  view checks matched both FP32 hashes and RGB8 pixels in an independent process.
- 701 recorded model/array reads: 684 new-run-generated inputs, two declared generic
  pretrained weights, and 15 Python `.pth` initialization files. Historical scene
  terminal reads: **zero**.
- Post-run checks reverified 143 stage-output files, 33 audit-evidence files and all
  raw input/reference hashes. The 3,500 DGH/visual scalar rows are continuous and finite.
- One fresh environment passed all entrypoint imports; a second empty environment
  passed the final installer, `pip check` and isolated module-path checks. All
  38 CPU tests passed in the isolated Linux environment. GitHub CI has not run yet.

Evidence is in [validation/fresh_garden_toys](validation/fresh_garden_toys).
`independent_reconstruction.json` is byte-identical to the original receipt;
public input/model-read summaries remove private filesystem paths and retain
original evidence SHA256 values. No historical scene model is embedded in this source package.

## Resource and time measurements

CPU calibration: **84,551.63 s (23 h 29 min)**. Guarded post-calibration pipeline:
**3,722.71 s (62 min)**, including initial reconstruction, all later stages,
verification and audit. Timings of nested stages must not be added to the guard
wall time. GPU6 was an RTX 4090 24 GB; CPU affinity was limited to cores 0 and 1,
math threads 1 and DataLoader workers 0. Highest sampled temperature was 80 C;
thermal pauses totaled 62.10 s. The largest recorded Torch allocation was about
18.14 GiB (Point-MAE); reserved memory reached about 23.13 GiB in initial training.
The 5 GiB disk floor and exclusive-device/current-boot-Xid checks remained enabled.

All completed scientific/verification processes exited. An earlier CPU-only
waiting controller was intentionally retired before any scene training to correct
the source-cache inventory; the active v2 controller completed normally. The
later proposed CPU-to-GPU retirement was never executed: the CPU calibration
finished naturally, so that approval request is obsolete.

## Honest scope and visual findings

This validates one complete execution profile from raw inputs. It does not prove
bit-identical retraining on another compiler/GPU, full-dataset reproduction, or
pixel identity to heterogeneous historical S12/S13/adopted-repair snapshots.
No benchmark metrics were computed and no checkpoint was selected by test scores.

Ten actual native PNGs were inspected across the fixed three training views.
The surrounding toys and scene are rendered, but the central shrub completion
still has stretched green sheet-like patches, especially in `IMG_2309` and
`IMG_2366`. DGH and the fixed visual arms do not eliminate those artifacts.
Successful execution/reload is not a claim of artifact-free or historical-best quality.

The optional GPU matcher passed one-pair compatibility only; see
[GPU_CALIBRATION.md](GPU_CALIBRATION.md). It is not silently substituted for the
CPU calibration in this evidence.

## Preserved preparation issues

The initial install lacked GLM headers; the headers were restored from verified
source. A later KNN download timed out; the identical pinned source wheel was
reused. The first entrypoint preflight lacked the venv `bin` in PATH; the corrected
preflight passed. The first GPU probe had an overly broad match-count assertion;
a fresh second probe passed. These preparation failures produced no scene training
updates. A Windows-only test invocation could not import Torch; the full suite
passed in the supported Linux environment.

Projection refinement emitted a NumPy divide warning in its retained `np.where`
implementation. Subsequent outputs, finite training curves and terminal field/render
checks passed; the warning is disclosed, not treated as a separate quality metric.

Third-party distribution items in [THIRD_PARTY.md](THIRD_PARTY.md) remain distinct
from technical validation. The package has not been pushed to GitHub.
