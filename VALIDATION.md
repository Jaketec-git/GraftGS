# Validation

## Raw-input example

The `E1_DGH_Visual-v1` profile completed on Inpaint360 **garden_toys** on 2026-12-03, with outputs and identities rechecked on 2026-12-04. It used CPU COLMAP 3.6 calibration followed by GPU training.

| Check | Recorded result |
| --- | --- |
| Declared training views | 116 RGB/mask pairs, including reference camera `test_IMG_2367` |
| Fresh camera estimation | All 116 views registered; 89,442 sparse points |
| Training chain | Initial reconstruction, deletion, depth completion, projection/refinement, E1, DGH500 and three independent visual arms |
| Terminal reconstruction | Four terminals passed all seven FP32 field checks |
| Native reload comparison | 12 view checks matched FP32 rendering and RGB8 pixels |
| Historical scene-terminal reads | Zero in the raw-input run |
| CPU calibration time | 84,551.63 s, approximately 23 h 29 min |
| Guarded GPU pipeline and verification | 3,722.71 s, approximately 62 min, including temperature pauses |

The measured environment was Linux, Python 3.9, CUDA 11.8 and an RTX 4090 24 GB, using two CPU cores with one math thread and DataLoader workers 0. Detailed stage budgets and output locations are in [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md).

Execution and independent reconstruction records are in [validation/fresh_garden_toys](validation/fresh_garden_toys). The 25 separately registered test views were not newly calibrated or evaluated by this training run. The reference's role is explicitly training data regardless of its filename prefix.

## Source and distribution checks

The current source layout places general scene components in `vendor/scene_pipeline`, uses `scene_manifest.json` for new run metadata and installs the bundled rasterizer directly. The source-layout update preserves training formulas and native model parameters; its source/AST comparisons are recorded in `provenance/layout_update.json`. Original upstream source identities and integrated adaptations are cited in [THIRD_PARTY.md](THIRD_PARTY.md).

Checks cover the pinned native source files, public file inventory/checksums, corrected masks, input/runtime contracts and CPU regression suite. The repository's [CPU invariants workflow](https://github.com/Jaketec-git/GraftGS/actions/workflows/tests.yml) runs these checks for published commits. These source-layout checks do not constitute a new GPU training or rendering run; the execution measurements above refer to the recorded validation.

## Interpretation

The complete measured example validates the raw-input execution path and terminal reload consistency. Seeds and pinned dependencies do not guarantee identical CUDA retraining across hardware or compilers. The downloadable gallery models have scene-specific historical parent stages and are identified separately in [MODEL_CARD.md](MODEL_CARD.md).

Native inspection renders may contain seams or stretched fragments, including the central shrub in garden_toys. Inspection/reload agreement is not a benchmark score. Evaluation uses the separate paired protocol in [EVALUATION.md](EVALUATION.md). The optional GPU calibration backend has one-pair compatibility evidence; the complete measured route used CPU calibration as documented in [GPU_CALIBRATION.md](GPU_CALIBRATION.md).
