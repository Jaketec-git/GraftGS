# Reproduction inputs v1

This directory accompanies the [garden_toys walkthrough](../../GARDEN_TOYS.md) and the [full training guide](../../FRESH_REPRODUCTION.md). Its small public inputs are included in the source checkout; no additional mask archive is required. Dataset photographs and generic pretrained weights are acquired separately.

## Contents

| Directory | Contents |
| --- | --- |
| `garden_toys_fresh/` | The fixed 116-view raw-input example, exact image/mask identities, supplied-reference identity, 25 separately registered test names, scene configuration, budgets and environment lock |
| `public_inputs/` | 116 corrected binary masks, byte-identical to the completed fresh run |
| `dataset_manifests/` | Ordered train/test lists and identities for 1,088 training RGB files (including 11 training references), 414 registered test files and 33 historical camera files across 11 scenes |
| `scene_recipes/` | Each gallery model's actual historical stages, source/config identities, teacher roles, required dependencies and unresolved reproduction gaps |
| `evidence_public/` | Public summaries of existing execution/reconstruction evidence, original receipt hashes and the 851-file executed source lock |
| `tools/verify_inputs.py` | Read-only mask and RGB verification; no calibration, training or rewriting |

## Use the fixed example

After installing the environment in the full guide, verify the bundled masks:

```bash
python validation/reproduction_inputs_v1/tools/verify_inputs.py --masks-only
```

Acquire the official `inpaint360.zip` listed in [dataset_sources.json](dataset_sources.json), extract it, and set the dataset root to the directory containing `garden_toys/images`. Check its 116 training RGB files and the bundled masks:

```bash
python validation/reproduction_inputs_v1/tools/verify_inputs.py --dataset-root /path/to/inpaint360
```

The exact reference is `garden_toys/images/test_IMG_2367.JPG`: training input 116, with camera ID `test_IMG_2367`. Its filename does not make it held-out GT. The 25 names in `garden_toys_fresh/test.txt` remain separate and were not freshly calibrated or evaluated by the completed run. Continue with [GARDEN_TOYS.md](../../GARDEN_TOYS.md) to bind paths and run the pipeline.

To check all registered RGB files, including the separately listed test images:

```bash
python validation/reproduction_inputs_v1/tools/verify_inputs.py --dataset-root /path/to/inpaint360 --all-scenes --include-tests
```

The expected count is 1,502 RGB files. Omitting `--include-tests` checks 1,088 training/reference files. This verifier always checks the 116 included garden_toys masks; it does not verify other scenes' masks or the 33 historical camera files. Preserve `fruits/images/test_test_IMG_2365.JPG` exactly. The historical dataset archive SHA256/version tag is unknown, so per-file identities are authoritative; mismatches are errors, not a reason to resize, rename or re-encode data.

## Scope of the historical recipes

The complete fresh example and the 11 historical gallery models are separate routes. The fresh `E1_DGH_Visual-v1` example has existing end-to-end execution and native-reload evidence. Every historical `recipe.json` retains `raw_end_to_end_reproduced_by_this_package: false`. The [recipe index](scene_recipes/README.md) lists the gallery versions and English command notes. `historical_runs/`, `historical_s13/` and related aliases describe provenance; the public CLI does not resolve them into a runnable historical training environment.

The final gallery PLYs are already available in [the native-model release](https://github.com/Jaketec-git/GraftGS/releases/tag/inpaint360-native-v1). Their complete inference state does not require the historical parent chain. Retraining those historical recipes does: teacher images, older masks, source environments and intermediate dependencies are not all public downloads. Nine Removed models are not direct ancestors of their completed counterparts. Historical teacher cameras are not independent evaluation holdouts.

## Provenance and checksums

The original scientific records, configurations, ordered lists, masks and verifier are retained byte-for-byte. User-facing instructions and notices are presented in English. Historical JSON records retain their original text and path aliases for provenance; these are not additional installation instructions.

`handoff_manifest.json` is the unchanged incoming manifest, including hashes of the original handoff instructions. Those original instruction files are replaced by English documentation here. `manifest.json` inventories the actual integrated files; `integration.json` records that adaptation and the incoming manifest SHA256. The repository-wide `SHA256SUMS.json` independently covers this directory.

`source_release.json` is the original handoff's source-base record. Its required commit `d84c5cdb0cf219882634aece7aadc69251cb7020` identifies the verified 0.3.0 implementation, and its null publication fields describe the handoff's status at creation. Use the current source checkout for these inputs and the updated documentation; all 851 files in the executed scientific source lock remain identical. The older `inpaint360-native-v1` source tag predates this input addition; its 25 model/reference assets remain unchanged.

No original RGB/reference/GT photographs, private filesystem paths or `_local_only` materials are included. See [PROJECT_SOURCE_LICENSE.txt](PROJECT_SOURCE_LICENSE.txt), [public_inputs/NOTICE.txt](public_inputs/NOTICE.txt) and the repository's original third-party notices. Packaging performed no new calibration, training, native rendering or model export, and reports no new benchmark results.
