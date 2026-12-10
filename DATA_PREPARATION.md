# Data preparation

## Inputs and downloads

| Input | Where to obtain it |
| --- | --- |
| Native completed/Removed scene models | [Model release and renderer guide](NATIVE_MODELS.md) |
| Original Inpaint360 RGB photographs | [Official dataset archive](https://drive.google.com/file/d/1YLpop12JRbzglJfx0FUFUZ2GLaBfZX_x/view), linked by the [official download script](https://github.com/dfki-av/Inpaint360GS/blob/main/scripts/download_inpaint360gs_dataset.sh) |
| Fixed garden_toys masks | `validation/reproduction_inputs_v1/public_inputs/garden_toys_corrected_masks`: 116 corrected PNGs |
| Ordered RGB/reference identities | `validation/reproduction_inputs_v1/dataset_manifests`: 1,088 training/reference and 414 registered test identities |
| Example scene configuration | `validation/reproduction_inputs_v1/garden_toys_fresh/scene.json` |
| Point-MAE / VGG19 generic weights | Download commands and pinned identities in [GARDEN_TOYS.md](GARDEN_TOYS.md#3-download-the-generic-pretrained-weights) |

Download `inpaint360.zip` and preserve its filenames and image encoding. The dataset root must contain scene directories such as `garden_toys/images`. The files are acquired from their original provider under its terms; the project supplies per-file identities for verification. Machine-readable acquisition information is in [dataset_sources.json](validation/reproduction_inputs_v1/dataset_sources.json).

## Verify the fixed example

After installing the environment in [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md), run:

```bash
# Included masks: 116 files.
python validation/reproduction_inputs_v1/tools/verify_inputs.py --masks-only

# Example RGB/reference and masks: 116 of each.
python validation/reproduction_inputs_v1/tools/verify_inputs.py --dataset-root /path/to/inpaint360

# Optional full RGB catalog verification: 1502 registered files.
python validation/reproduction_inputs_v1/tools/verify_inputs.py \
  --dataset-root /path/to/inpaint360 --all-scenes --include-tests
```

The verifier checks byte length, SHA256, dimensions and mask binary values without modifying inputs. `--all-scenes` without `--include-tests` checks the 1,088 training/reference RGB files. Every mode checks the 116 bundled garden_toys masks. The optional full catalog check reads the registered test images for identity verification only; it does not add them to training. Preserve `fruits/images/test_test_IMG_2365.JPG` exactly.

## garden_toys input contract

- RGB size: 2933 × 1905. Masks: 1466 × 952 at declared resolution 2.
- Polarity: `white_remove`; white 255 removes the object and black 0 retains the scene.
- Reference: `garden_toys/images/test_IMG_2367.JPG`, camera `test_IMG_2367`, the 116th training input.
- Ordered training list: `garden_toys_fresh/train.txt`; separate 25-image test list: `garden_toys_fresh/test.txt`.
- Fixed inspection cameras: `IMG_2252`, `IMG_2309`, `IMG_2366`.

The reference is the registered official RGB file, already aligned to its declared camera. Its role comes from the explicit training list, not its `test_` prefix. The measured fresh run calibrated and trained the 116 training views. Follow [GARDEN_TOYS.md](GARDEN_TOYS.md) to bind paths and run the complete example.

## Your own scene

```text
my_scene/
  images/               # original rectified RGB at a common raw size
  masks/                # binary <image_stem>.png for each training image
  reference/clean.png    # supplied clean image aligned to its declared camera
  train.txt             # explicit ordered filenames, including extensions
weights/
  pretrain.pth
  vgg19-dcbb9e9d.pth
```

Use `tools/make_fresh_config.py` as shown in [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md#3-register-the-scene). Declare mask resolution 1 for raw-size masks or the training resolution for downsampled masks. Keep the reference identity, mask polarity and train/evaluation roles explicit. The input validator checks dimensions, binary values and orientation; it does not silently align a reference or select a different one. The calibration profile estimates a new PINHOLE camera solution from the declared rectified training images.

## Evaluation

Use [EVALUATION.md](EVALUATION.md) for paired predictions/GT, camera identities and preprocessing. Released native reference PNGs are model renders, not GT photographs. Historical teacher-camera roles are recorded with the models; teacher views are not independent evaluation holdouts. The released inspection poses and registered evaluation lists have distinct purposes.
