# GraftGS

## Grafting Gaussians by Shape Inheritance and Color Harmonization for 3D Scene Inpainting

**Ming Yang¹ · Yaoxing Wang¹ · Shuohui Shi² · Jiaxu Tian¹ · Chaowei Wang¹ · Jingjun Sun¹ · Shan Gao¹**  
¹ Northwestern Polytechnical University · ² Chang’an University

[Project page](https://jaketec-git.github.io/GraftGS/) · [Native models](https://github.com/Jaketec-git/GraftGS/releases/tag/inpaint360-native-v1) · [Training guide](FRESH_REPRODUCTION.md) · [garden_toys walkthrough](GARDEN_TOYS.md)

![GraftGS pipeline](https://jaketec-git.github.io/GraftGS/assets/paper/pipeline-1100.webp)

GraftGS completes 3D scenes by transferring compatible Gaussian shapes from the retained scene, adapting the completion with surface guidance, and coordinating color increments over a surface graph. The native Gaussian models support novel-view rendering.

## What is available

| Goal | Entry point | Scope |
| --- | --- | --- |
| Download the project-page models | [Native model guide](NATIVE_MODELS.md) | 11 Inpaint360 scenes; 11 completed + 11 Removed complete FP32 PLYs |
| Render the released state | [Renderer instructions](NATIVE_MODELS.md#2-install-the-native-renderer) | 9 inspection poses per scene; 3 native reference poses per model |
| Train from images, masks and a clean reference | [Full reproduction guide](FRESH_REPRODUCTION.md) | Existing `E1_DGH_Visual-v1` source; one complete garden_toys run validated |
| Reproduce the fixed garden_toys example | [Step-by-step walkthrough](GARDEN_TOYS.md) | 116 included corrected masks, exact ordered RGB/reference identities, existing end-to-end evidence |
| Prepare your dataset | [Data preparation](DATA_PREPARATION.md) | Explicit image/mask pairing, training split and reference identity |
| Inspect validation/evaluation | [Validation](VALIDATION.md), [evaluation](EVALUATION.md) | Measured execution evidence and a separate fixed-pair evaluation protocol |

The public native collection contains the models currently shown on the project page. Their scene-specific historical versions are listed in [NATIVE_MODELS.md](NATIVE_MODELS.md#4-model-identities-and-reproducibility-scope). The fresh training profile is a separate pipeline; it is not claimed to retrain every historical gallery model identically.

## Quick start: download a model

```bash
# Clone only the source branch; website/media branches are large.
git clone --depth 1 --single-branch --branch main https://github.com/Jaketec-git/GraftGS.git
cd GraftGS

# Python 3.9+, standard library only; no GPU required to download.
python tools/download_models.py --scene cube --variant graftgs
python tools/download_models.py --scene cube --variant graftgs --verify-only
```

Use `--scene all` for eleven scenes, `--variant both` to include Removed comparisons, and `--references` for the 66 native reference PNGs. Transfers are resumable; both gzip and decompressed PLY checksums are verified. Large models are GitHub Release assets, outside the source history. See [NATIVE_MODELS.md](NATIVE_MODELS.md) for storage requirements, rendering and provenance.

## Train from raw inputs

Follow [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md) in order:

1. Install the pinned Linux/Python 3.9/CUDA 11.8 environment and native dependencies.
2. Provide training RGB images, binary target masks, one supplied clean reference aligned to its declared training camera, and generic Point-MAE/VGG weights.
3. Generate and validate a scene configuration; register a new run directory.
4. Estimate new cameras with COLMAP and train the initial 30,000-iteration Gaussian scene.
5. Remove the target, complete depth, refine projected supervision, run E1 geometric adaptation and DGH color harmonization.
6. Run three independent visual refinement arms, reconstruct their saved state, and inspect native renders and provenance receipts.

Commands, input layouts, budgets, outputs and resume behavior are documented there. The measured garden_toys run used CPU COLMAP (about 23 h 29 min) followed by about 62 min for the guarded GPU pipeline and checks. The optional GPU-calibration backend has only an isolated compatibility check; see [GPU_CALIBRATION.md](GPU_CALIBRATION.md). For the fixed example, [GARDEN_TOYS.md](GARDEN_TOYS.md) connects official RGB acquisition, the 116 bundled corrected masks, checksum verification, path configuration and the complete pipeline. Photographs (including the exact training reference) and generic weights remain external downloads. [DATA_PREPARATION.md](DATA_PREPARATION.md) records the available inputs and historical-recipe gaps.

## Reproducibility and provenance

The native release preserves all seven FP32 inference fields, degree-3 SH and `filter_3D`; it is distinct from the quantized browser representation. Historical teacher use and scene-specific parents remain disclosed. Nine Removed comparison models are not direct ancestors of the completed models. No model parameters, benchmark scores or training results were changed for packaging.

The optional 18-scene/54-terminal historical visual-refinement catalog is documented in [SNAPSHOT_REPRODUCTION.md](SNAPSHOT_REPRODUCTION.md); its external assets are not part of this 22-model release. The new [reproduction input bundle](validation/reproduction_inputs_v1/README.md) also records all 11 scenes' ordered splits and historical recipes. Those records do not supply every historical training dependency; no all-scene fresh-training or benchmark equivalence is claimed. See [RELEASE_STATUS.md](RELEASE_STATUS.md).

## Acknowledgements and terms

The implementation retains components and notices from [GPGS](https://github.com/yongjoon99/GPGS), [RaDe-GS](https://github.com/HKUST-SAIL/RaDe-GS), [3D Gaussian Splatting](https://github.com/graphdeco-inria/gaussian-splatting), and [Point-MAE](https://github.com/Pang-Yatian/Point-MAE); see [THIRD_PARTY.md](THIRD_PARTY.md). Documentation follows the installation/data/staged-running organization of [AuraFusion360](https://github.com/kkennethwu/AuraFusion360_official); its training commands are not substituted for this implementation.

Project-owned contributions use the research/non-commercial terms in [LICENSE](LICENSE). Upstream components retain their licenses. Dataset images and generic pretrained weights remain subject to their original providers’ terms.
