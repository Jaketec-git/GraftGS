# GraftGS

## Grafting Gaussians by Shape Inheritance and Color Harmonization for 3D Scene Inpainting

**Ming Yang¹ · Yaoxing Wang¹ · Shuohui Shi² · Jiaxu Tian¹ · Chaowei Wang¹ · Jingjun Sun¹ · Shan Gao¹**

¹ Northwestern Polytechnical University · ² Chang’an University

[arXiv:2612.30480](https://arxiv.org/abs/2612.30480) · [Project page](https://jaketec-git.github.io/GraftGS/) · [Models](https://github.com/Jaketec-git/GraftGS/releases/tag/inpaint360-native-v1) · [Training guide](FRESH_REPRODUCTION.md) · [garden_toys example](GARDEN_TOYS.md)

![GraftGS pipeline](https://jaketec-git.github.io/GraftGS/assets/paper/pipeline-1100.webp)

GraftGS completes 3D scenes by transferring compatible Gaussian shapes from the retained scene, adapting the completion with surface guidance, and coordinating color increments over a surface graph. The completed Gaussian models support novel-view rendering.

## Getting started

| Goal | Instructions |
| --- | --- |
| Download and render the 11 Inpaint360 scenes | [Native model guide](NATIVE_MODELS.md) |
| Run the fixed 116-view garden_toys example | [Step-by-step walkthrough](GARDEN_TOYS.md) |
| Train on your images, masks and clean reference | [Complete training guide](FRESH_REPRODUCTION.md) |
| Prepare and verify inputs | [Data preparation](DATA_PREPARATION.md) |
| Inspect measured execution and model provenance | [Validation](VALIDATION.md), [model card](MODEL_CARD.md) |

The source includes the training stages, CUDA rasterizer, geometry-completion code, input verification and stage orchestration. Install these bundled implementations using the commands below; a second source checkout is not required. Component origins and licenses are documented in [THIRD_PARTY.md](THIRD_PARTY.md).

## Download a model

```bash
git clone --depth 1 --single-branch --branch main https://github.com/Jaketec-git/GraftGS.git
cd GraftGS

# Python 3.9+, standard library only.
python tools/download_models.py --scene cube --variant graftgs
python tools/download_models.py --scene cube --variant graftgs --verify-only
```

Use `--scene all` for all 11 scenes, `--variant both` for the Removed/completed pairs, and `--references` for 66 native reference PNGs. The release contains 22 complete FP32 PLYs with degree-3 SH and `filter_3D`; downloads resume and verify both compressed and native checksums. [NATIVE_MODELS.md](NATIVE_MODELS.md) covers installation, rendering and storage.

## Train from raw inputs

Start with [GARDEN_TOYS.md](GARDEN_TOYS.md) for the fixed example, or [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md) for another scene:

1. Install the pinned Linux/Python 3.9/CUDA 11.8 environment and bundled native extensions.
2. Obtain the official training RGB and generic pretrained weights; verify the input identities. The example's 116 corrected masks are included in the source checkout.
3. Bind your input/weight paths and register a new run directory.
4. Estimate cameras, reconstruct the initial Gaussian scene and remove the masked object.
5. Complete depth, refine projected supervision, and run geometric adaptation and graph-based color harmonization.
6. Run the independent visual refinement arms, reconstruct their saved state and inspect the native renders.

The measured garden_toys example covers the complete raw-input `E1_DGH_Visual-v1` profile. The 11 downloadable gallery scenes are saved native model states with scene-specific histories; [MODEL_CARD.md](MODEL_CARD.md) describes their provenance. Installation commands, stage budgets, outputs and resume behavior are included in the guides.

## Source layout

| Location | Contents |
| --- | --- |
| `graftgs/` | Input preparation, staged execution, Gaussian reconstruction, refinement and evaluation |
| `vendor/scene_pipeline/` | Bundled scene reconstruction, deletion, depth completion, projection and image-refinement components |
| `vendor/e1_overlay/` | Integrated geometry-adaptation stage |
| `vendor/rasterizer/` | Source-pinned native CUDA rasterizer with required GLM headers |
| `tools/` | Installation, source/model verification, downloading and rendering commands |
| `validation/reproduction_inputs_v1/` | Corrected masks, fixed scene configuration and ordered image identities |

## Acknowledgements and references

The bundled general scene pipeline is derived from [GPGS — Consistent 3D Object Removal via Geometry-Aware 3D Inpainting and Projected Image Refinement in 3D Gaussian Splatting](https://github.com/yongjoon99/GPGS), by Yongjoon Lee and Donghyeon Cho. We retain its source attribution and document the pinned revision and integrated files in [THIRD_PARTY.md](THIRD_PARTY.md).

We also acknowledge [RaDe-GS](https://github.com/HKUST-SAIL/RaDe-GS), [3D Gaussian Splatting](https://github.com/graphdeco-inria/gaussian-splatting), [Point-MAE](https://github.com/Pang-Yatian/Point-MAE), and the other components listed in the third-party notices. Documentation organization takes inspiration from [AuraFusion360](https://github.com/kkennethwu/AuraFusion360_official).

Project-owned contributions use the research/non-commercial terms in [LICENSE](LICENSE). Third-party components, datasets and pretrained weights retain their original terms and attribution.
