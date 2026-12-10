# Data preparation

## Choose the reproduction route

The [released native models](NATIVE_MODELS.md) can be downloaded and rendered without the original training photographs. For training, start with the [fixed garden_toys walkthrough](GARDEN_TOYS.md) or use the [general raw-input guide](FRESH_REPRODUCTION.md) for your own scene.

| Item | Public availability |
| --- | --- |
| 22 native Removed/completed PLYs | GitHub Release `inpaint360-native-v1` |
| 99 inspection cameras, field semantics, per-scene model identity | Included in Git |
| 66 native model reference PNGs | Release asset; these are not GT photographs |
| Exact corrected garden_toys masks | 116 PNGs included in `validation/reproduction_inputs_v1/public_inputs/garden_toys_corrected_masks` |
| Fixed garden_toys configuration, 116 ordered training views, 25 separate test names | Included in `validation/reproduction_inputs_v1/garden_toys_fresh` |
| Original dataset RGB and supplied clean reference | Obtain from the official dataset; exact filenames, sizes, dimensions and SHA256 are included |
| All 11 scenes' ordered train/test lists | Included: 1,088 training/reference RGB files and 414 registered test files |
| Historical camera-file identities | Included: 33 records; fresh training estimates a new camera solution |
| Historical gallery recipes | Actual stages, parents, budgets, source/config identities and gaps recorded; not all dependencies or portable retraining commands are supplied |
| Other scenes' historical training masks | Not included as complete public mask sets |
| Generic Point-MAE/VGG weights | Official download URLs and SHA256 checks in the training guides/configuration |

## Official data acquisition

- **Inpaint360 / Inpaint360GS:** use the [original project](https://dfki-av.github.io/inpaint360gs/), [official repository](https://github.com/dfki-av/Inpaint360GS), and its [dataset download script](https://github.com/dfki-av/Inpaint360GS/blob/main/scripts/download_inpaint360gs_dataset.sh). The recorded archive is [inpaint360.zip](https://drive.google.com/file/d/1YLpop12JRbzglJfx0FUFUZ2GLaBfZX_x/view); `others.zip` is not required. Machine-readable acquisition records are in [dataset_sources.json](validation/reproduction_inputs_v1/dataset_sources.json).
- **360-USID:** [AuraFusion360](https://github.com/kkennethwu/AuraFusion360_official) provides its official dataset links, including [Hugging Face](https://huggingface.co/datasets/kkennethwu/360-USID). The current native-model and reproduction-input releases cover Inpaint360; the separate historical USID catalog is not an additional complete input release.

Original photographs and references are not redistributed here. Their providers retain their terms; a repository or project-page license is not automatically a license for every dataset asset. The historical dataset version tag and archive SHA256 are unknown. Use the exact per-file identities to validate a newly obtained archive. Do not infer agreement from the archive filename.

## Verify inputs before preparing a run

Activate the environment installed by the [training guide](FRESH_REPRODUCTION.md#1-install-in-a-new-environment), which includes Pillow. Run from the source root:

```bash
# Included masks only: 116 masks, 0 RGB files.
python validation/reproduction_inputs_v1/tools/verify_inputs.py --masks-only

# Fixed fresh example: 116 masks and 116 training/reference RGB files.
python validation/reproduction_inputs_v1/tools/verify_inputs.py --dataset-root /path/to/inpaint360

# Optional catalog verification: 116 masks and all 1502 registered RGB files.
python validation/reproduction_inputs_v1/tools/verify_inputs.py \
  --dataset-root /path/to/inpaint360 --all-scenes --include-tests
```

The dataset root directly contains scene directories such as `garden_toys/images`. With `--all-scenes` but without `--include-tests`, the expected RGB count is 1,088. The verifier checks bytes/SHA256 and dimensions, and checks mask mode/binary values. It reads only and does not rename, resize or rewrite data. It checks the 116 included garden_toys masks in every mode; it does not verify other scenes' masks or the 33 historical camera files. Preserve the exact filename `fruits/images/test_test_IMG_2365.JPG`.

Input SHA verification establishes file identity, not a successful new training run. The recorded 414 test identities describe the registered historical test lists; historical PP-teacher use is disclosed in each recipe, and teacher cameras cannot be treated as independent evaluation holdouts.

## Fixed garden_toys example

The 116 training photographs are 2933 × 1905. The bundled corrected masks are 1466 × 952 at declared resolution 2, with `white_remove` polarity: 255 removes the object and 0 retains the scene. Do not interpolate or repaint these masks.

The supplied clean reference is the exact official file `garden_toys/images/test_IMG_2367.JPG`, camera ID `test_IMG_2367`, at training-list index 115 (the 116th entry). It is registered as training data and excluded from `garden_toys_fresh/test.txt`. Its identity, including SHA256, is recorded in `garden_toys_fresh/input_manifest.json`; there is no separate missing reference-generation step.

[GARDEN_TOYS.md](GARDEN_TOYS.md) shows how to replace only the five filesystem paths in the fixed `scene.json`, keeping the ordered training list, reference camera, resolutions, mask polarity and inspection cameras unchanged. It then runs the existing `prepare`, CPU `calibrate` and guarded `run` commands. The 25 separate test images were not newly calibrated or evaluated by the completed fresh validation.

## Registering a different scene

```text
my_scene/
  images/               # original rectified training RGB, same raw dimensions
  masks/                # binary <image_stem>.png for every training image
  reference/clean.png    # supplied clean image, aligned to reference_camera
  train.txt             # ordered filenames, including extensions
weights/
  pretrain.pth
  vgg19-dcbb9e9d.pth
```

Use `tools/make_fresh_config.py` as shown in [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md#3-register-the-scene). Roles come from the explicit training list and reference identity, not filename heuristics. Keep independent evaluation images outside the training list.

Use mask resolution 1 for raw-size masks or the explicitly declared training resolution for downsampled masks. The fresh validator rejects nonbinary masks, inconsistent dimensions, EXIF rotations, missing files and ambiguous reference IDs. It does not automatically align or resize a supplied reference to hide a mismatch. The camera-estimation profile assumes rectified PINHOLE images from one shared camera and recalibrates the declared training views; it does not import an old scene's COLMAP solution or point cloud.

## Historical recipe scope

The [11-scene recipe index](validation/reproduction_inputs_v1/scene_recipes/README.md) documents the actual gallery versions, historical dependencies and remaining gaps. Its logical aliases are provenance records, not paths resolved by the public CLI. Every historical recipe retains `raw_end_to_end_reproduced_by_this_package: false`.

Some older mask sets, teacher images, intermediate models, surface graphs and environments are not public downloadable inputs. Publishing their identities does not make the full historical training chain executable. The complete terminal PLYs remain independently downloadable/renderable, while the separate fresh garden_toys route supplies the exact raw-input example. The two routes should not be described as pixel-identical reconstructions of one another.

## Evaluation stays separate

Benchmark evaluation requires a complete paired prediction/GT manifest, fixed camera identities and preprocessing contract; see [EVALUATION.md](EVALUATION.md). Nine released inspection poses per scene are not the full test set, and native reference renders are not ground truth. No new scores are reported by this release.
