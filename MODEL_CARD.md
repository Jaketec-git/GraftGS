# Native Inpaint360 models

The [native-model release](https://github.com/Jaketec-git/GraftGS/releases/tag/inpaint360-native-v1) contains 11 completed scenes and their 11 Removed comparison states, with 99 inspection camera poses and 66 native reference PNGs. Each PLY is a self-contained FP32 Gaussian inference state with degree-3 spherical harmonics and the native `filter_3D` field. Compressed and native identities are recorded in `models/inpaint360_release.json`.

| Scene | Completed state | Gaussians |
| --- | --- | ---: |
| `cube` | PracticalSurface + 500 | 973,970 |
| `bag` | S12 v4 | 1,637,664 |
| `car` | S13 + ColorConsistency1500 | 3,580,999 |
| `cone_red` | ConnectedSurface + 500 | 4,287,074 |
| `cone_yellow` | ConnectedSurface + 500 | 2,706,541 |
| `doppelherz` | PracticalSurface + 500 | 1,856,857 |
| `fruits` | Coverage + ColorPolish500 | 993,310 |
| `garden_toys` | Corrected E1 + DGH500 | 2,601,061 |
| `redbull` | S13 + LocalColor1000 | 2,023,518 |
| `toys` | S13 + LocalColor1000 | 1,345,731 |
| `truck` | S13 | 1,180,790 |

## Training and comparison provenance

The completed gallery states have scene-specific accumulated parents and refinements. Historical teacher-image use and comparison lineage are retained in the per-scene metadata under `models/inpaint360_native`. Nine Removed states are not direct ancestors of their completed counterparts; these are paired display comparisons, not controlled common-start ablations. Teacher cameras are not independent evaluation holdouts.

The raw-input `E1_DGH_Visual-v1` example estimates a new camera solution and trains all stages from the registered images, masks and reference. Its measured garden_toys run is documented in [VALIDATION.md](VALIDATION.md). A newly trained example and a historical gallery state can have different pixels and parent histories.

## Use and interpretation

Follow [NATIVE_MODELS.md](NATIVE_MODELS.md) to download and render the models. The native states retain the registered geometry, opacity, color and artifacts, including seams, blur and stretched fragments. Browser previews use a separate representation. Native reference PNGs are model renders, not GT photographs; benchmark evaluation follows [EVALUATION.md](EVALUATION.md).

The advanced 18-scene/54-terminal snapshot interface uses an existing registered asset directory as described in [SNAPSHOT_REPRODUCTION.md](SNAPSHOT_REPRODUCTION.md). It is a separate catalog from this native-model download collection.

Source contributions, upstream components, datasets and weights retain their terms in [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).
