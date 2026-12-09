# Data preparation

## Choose the reproduction route

The [released native models](NATIVE_MODELS.md) can be downloaded and rendered without the original training photographs. Retraining requires training RGB, binary target masks, a supplied clean reference aligned to one declared training camera, and generic pretrained Point-MAE/VGG weights.

| Item | Public release status |
| --- | --- |
| 22 native Removed/completed PLYs | GitHub Release `inpaint360-native-v1` |
| 99 inspection cameras, field semantics, per-scene model identity | Included in Git |
| 66 native model reference PNGs | Release asset; not GT photographs |
| Fresh garden_toys configuration and 116-view ordered list | `validation/fresh_garden_toys/scene.template.json` |
| Original dataset RGB | Obtain from the original dataset provider |
| Exact corrected masks and clean reference used by the fresh validation | Not included; the corresponding public input bundle is pending |
| Exact historical recipes/input closure for every gallery model | Not included; gallery models use different historical parents |
| Generic Point-MAE and VGG weights | Official URLs and SHA256 checks in the fresh guide/config |

## Dataset sources

- **Inpaint360 / Inpaint360GS:** [original project](https://dfki-av.github.io/inpaint360gs/), [official repository](https://github.com/dfki-av/Inpaint360GS), and its [dataset download script](https://github.com/dfki-av/Inpaint360GS/blob/main/scripts/download_inpaint360gs_dataset.sh). Obtain the dataset under its original terms. Our public PLYs are trained model states, not a redistribution of the original image dataset. These upstream links are acquisition entry points; a newly downloaded upstream archive has not been asserted to match our recorded input bytes without checking the input identities.
- **360-USID:** [AuraFusion360](https://github.com/kkennethwu/AuraFusion360_official) provides its official dataset links, including [Hugging Face](https://huggingface.co/datasets/kkennethwu/360-USID). This source release retains a separate historical USID catalog; the current native PLY release contains Inpaint360 only.

Do not use another method's train/test heuristics or assume every filename containing `test` has the same role in every protocol. GraftGS reads an explicit ordered training list and a declared reference camera. All held-out evaluation images must remain outside the training list. The existing garden_toys validation intentionally declares `test_IMG_2367` as its training reference camera; its role is recorded in the configuration rather than inferred from its prefix.

## Required scene layout

```text
my_scene/
  images/               # original rectified training RGB, same raw dimensions
  masks/                # binary <image_stem>.png for every training image
  reference/clean.png    # supplied clean image, already aligned to reference_camera
  train.txt             # ordered filenames, including extensions
weights/
  pretrain.pth
  vgg19-dcbb9e9d.pth
```

Mask polarity and resolution are explicit. With `white_remove`, values 255 select the target object; `white_keep` uses the inverse convention. Values must be binary. Use `--mask-resolution 1` for masks at raw image size or the declared training resolution for downsampled masks. Mask downsampling uses nearest-neighbor interpolation. The fresh input validator rejects nonbinary masks, inconsistent dimensions, rotated images, missing files and ambiguous reference IDs. It never resizes or registers the supplied reference to make a mismatch disappear.

The registered camera-estimation profile assumes already rectified PINHOLE images from one shared camera. It recalibrates from declared training images. An existing COLMAP directory or historical point cloud is not an input to this fresh route.

For the recorded garden_toys example, copy `validation/fresh_garden_toys/scene.template.json` outside the repository, replace only the input/weight paths, and preserve its ordered training list, reference identity, resolution and inspection cameras. To run your own scene, use `tools/make_fresh_config.py` as documented in [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md).

## What is needed to close exact input reproduction

For the recorded fresh example, the remaining input bundle must identify the 116 original images, corrected masks and supplied reference by relative path, size and SHA256, with a legitimate acquisition path. For each historical gallery model, a separate recipe must describe the actual parent stages, source/config versions and required dependencies. A missing historical dependency must be declared rather than replaced with a visually similar checkpoint.

Until those bundles are published, the supported public routes are loading the released native states, and running the existing fresh pipeline on inputs you supply. The successful fresh garden_toys validation remains documented evidence; it is not a claim that all necessary dataset inputs are embedded in a clone.

## Evaluation stays separate

Benchmark evaluation requires its own complete paired prediction/GT manifest, fixed camera identities and preprocessing contract. See [EVALUATION.md](EVALUATION.md). The nine released inspection poses per scene are not the full test set, and native reference renders are not ground truth. No new scores are reported by this release.
