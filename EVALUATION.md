# Frozen evaluation profile

Profile: `rgb8-uniform7-samplecov-lpips-alex-v1`.

- Predictions: decoded native uint8 RGB, normalized to FP32 [0,1]. MAE/MSE/PSNR reductions then use FP64, matching the recorded evaluator.
- Quantization: clamp [0,1], multiply 255, add 0.5, floor. This is not NumPy's round-to-even.
- SSIM: 7×7 uniform window, stride 1, valid windows (no padding), sample covariance correction 49/48, C1=0.01² and C2=0.03²; average RGB/window scores.
- LPIPS: AlexNet and LPIPS-v0.1 linear heads with the recorded weight hashes; input normalized to [-1,1]. No silent weight download or backbone substitution.
- Empty masks: null metrics and zero support, not a zero error. SSIM for sides below 7 and LPIPS for sides below 64 are null with their valid counts preserved.
- R/P: raw masked MAE/MSE/PSNR; never evaluate a zero-filled masked image as if it were a full image.
- Bbox: identical frozen integer crop for every variant; no resize. Full-image bboxes remain full-image bboxes.
- Aggregation: mean of per-view metric values, then scene-equal and view-weighted summaries, separately for each dataset. PSNR is not recomputed from a pooled MSE.
- Perfect matches have infinite PSNR. JSON writes `"Infinity"`, not an invalid JSON numeric literal or an arbitrary finite cap.

GT must use one explicitly registered transform: `identity` for a prepared RGB8 target of the exact dimensions, or `PIL-BICUBIC-RGB8` for a frozen original-to-evaluation-size workflow. These are different protocols. Record the original file hash and the decoded processed pixel hash. Do not pick the transform with the better score. The evaluator rejects different GT processing, frozen region/start identities or camera sets across comparison groups. It also rejects per-view checkpoint changes and native/PP mixing within a scene/variant.

## Pair manifest

All terminal models must be frozen before evaluation. Provide one row per dataset, scene, variant and camera:

```json
{
  "schema": "graftgs_evaluation_pairs_v1",
  "profile": "rgb8-uniform7-samplecov-lpips-alex-v1",
  "all_terminals_frozen_before_evaluation": true,
  "pairs": [{
    "dataset": "Inpaint360",
    "scene": "bag",
    "variant": "ColorFit",
    "prediction_stage": "native",
    "camera": "test_IMG_0186",
    "gt_camera": "test_IMG_0186",
    "camera_mapping_evidence": "SHA256 of the reviewed source-to-camera mapping",
    "model_identity": "the catalog variant's artifact/field identity",
    "historical_teacher_view": false,
    "size": [1471, 952],
    "prediction": {"path": "renders/test_IMG_0186.png", "SHA256": "actual file SHA256"},
    "gt": {"path": "targets/test_IMG_0186.png", "SHA256": "actual file SHA256", "transform": "identity"}
  }]
}
```

The example is a schema illustration, **not a verified claim that this bag camera is independent of all historical teachers**. Replace the teacher flag from the actual historical fitting registration. Filename prefixes do not define legality or split membership.

Optional `regions` is an NPZ record with `path` and `SHA256`. It contains boolean H×W arrays `R`, `P` and optionally integer `bbox=[x0,y0,x1,y1]` (exclusive upper bounds). Optional `start` is a checked RGB8 path/hash record for P-region edit magnitude relative to the complete parent. Keep regions fixed across variants.

Historical S12/S13 stages may have used PP teachers at evaluation poses. The last refinement stage's absence of test GT reads does not erase that history. The report preserves the teacher flag per row; do not label all those rows as independent held-out evidence.

## LPIPS assets

- AlexNet: SHA256 `7be5be791159472b1fbf3c69796f7cb30dca7ad8466c2df70058c37116cdee02`.
- LPIPS Alex v0.1: SHA256 `df73285e35b22355a2df87cdb6b70b343713b667eddbda73e1977e0c860835c0`.

The implementation was checked numerically against the actual historical `lpipsPyTorch`. Use weights from the original torchvision/PerceptualSimilarity sources with these hashes.

No historical metric CSV is rewritten by these tools. The final visual snapshot has no new canonical benchmark claim; a new evaluation must name its model set and target-processing profile.

Comparison variants must cover the same scenes and cameras within each dataset. A variant cannot mix native and PP predictions across scenes.
