# Released Inpaint360 models

The [Inpaint360 native model release](https://github.com/Jaketec-git/GraftGS/releases/tag/inpaint360-native-v1) contains the **11 completed scenes shown on the project page**, their 11 Removed comparison models, 99 recorded camera poses, and 66 frozen native reference renders. Download only the scene you need. Large model files are Release assets, so cloning the source branch does not download them.

These are complete FP32 native Gaussian PLYs, losslessly compressed with gzip. All original points, added points, degree-3 spherical harmonics, opacity logits, log-scales, quaternion fields and `filter_3D` are preserved. They are distinct from the quantized browser models.

## 1. Download and verify

Python 3.9 or newer is sufficient for downloading; this step needs no CUDA or third-party Python packages.

```bash
git clone --depth 1 --single-branch --branch main https://github.com/Jaketec-git/GraftGS.git
cd GraftGS

# Start with the completed Cube model.
python tools/download_models.py --scene cube --variant graftgs

# Or download both models for the synchronized comparison.
python tools/download_models.py --scene cube --variant both --references

# All eleven completed scenes (omit Removed models if you do not need them).
python tools/download_models.py --scene all --variant graftgs

# Full collection: 22 native models plus 66 native reference PNGs.
python tools/download_models.py --scene all --variant both --references

# Read-only offline check of files already downloaded.
python tools/download_models.py --scene all --variant both --references --verify-only
```

The downloader resumes an interrupted compressed transfer when the server supports byte ranges. It verifies both the compressed asset and the decompressed PLY against SHA256 before accepting a model. A changed existing model is reported, not overwritten. Rerun the same command after a network interruption. If a completed partial has a checksum error, inspect/remove only the reported `.part` file or use a fresh destination. `--list` displays the download sizes without transferring files. Use `--output /path/to/models` to select storage.

The full native PLY collection occupies **11,325,697,718 bytes** (about 10.55 GiB). Allow additional space for compressed downloads, reference PNGs, and render outputs; **25 GiB free** is a practical starting allocation for the entire collection. Downloads are cached in `.downloads/` under your selected model directory. After verification, you can remove that cache if you do not need offline reinstalling; keep the `.ply` files.

```text
data/inpaint360_native/
  scenes/
    cube/
      models/{removed,graftgs}.ply
      references/<camera_id>/{removed,graftgs}.png
    bag/...
  .downloads/                    # compressed download cache
models/inpaint360_native/        # camera, semantics and provenance metadata in Git
models/inpaint360_release.json   # exact download URLs, file sizes and SHA256
```

Cube is included directly in this public release. Users do not need the private/local handoff's separate older Cube package. The archived per-scene `models.json` records retain their original handoff storage descriptions; **`models/inpaint360_release.json` defines the public download layout**.

## 2. Install the native renderer

The recorded target is Linux x86-64, Python 3.9, CUDA toolkit 11.8, PyTorch 2.0.0+cu118, and an RTX 4090 (24 GB). Use a fresh environment and a GPU allocated to you. The bundled rasterizer retains its original source/license notices. You do not need to install COLMAP or the training-only Point-MAE extensions merely to render these PLYs.

```bash
python3.9 -m venv /path/to/new/graftgs-render-env
source /path/to/new/graftgs-render-env/bin/activate
python -m pip install pip==25.3 setuptools==80.9.0 wheel==0.45.1
python -m pip install torch==2.0.0+cu118 torchvision==0.15.1+cu118 --index-url https://download.pytorch.org/whl/cu118
python -m pip install -r requirements-runtime.txt
export CUDA_HOME=/usr/local/cuda-11.8
export TORCH_CUDA_ARCH_LIST=8.9
export MAX_JOBS=1
python tools/check_release.py > /tmp/graftgs-release-check.json
python -m pip install --no-build-isolation ./vendor/rasterizer
export PYTHONPATH="$PWD"
```

The architecture setting is for the recorded RTX 4090. Change it to your allocated hardware's compute capability when appropriate. Changing CUDA/compiler/hardware may change rasterization numerics; the reference comparison below records the difference rather than assuming equality.

## 3. Render the released model

First check the model identity and selected camera without importing CUDA:

```bash
python tools/render_released.py --scene cube --model graftgs \
  --assets data/inpaint360_native --camera default \
  --output outputs/cube_graftgs --check-inputs
```

Then render with the existing resource guard. Replace `--gpu 0` with your allocated physical GPU or UUID and use a new output directory:

```bash
python tools/run_guarded.py --gpu 0 --log-dir outputs/cube_render_guard -- \
  python tools/render_released.py --scene cube --model graftgs \
  --assets data/inpaint360_native --camera reference \
  --compare-reference --output outputs/cube_graftgs

python tools/run_guarded.py --gpu 0 --log-dir outputs/cube_removed_guard -- \
  python tools/render_released.py --scene cube --model removed \
  --assets data/inpaint360_native --camera reference \
  --compare-reference --output outputs/cube_removed
```

`default` selects the first recorded camera; `reference` selects the three poses with frozen native reference PNGs; `all` selects the nine released inspection poses. A specific camera ID is also accepted. The 99 released poses are inspection/navigation poses, not the full benchmark evaluation set. No model is independently centered, normalized, recolored, or truncated. Both sides use the same original scene coordinate system.

`render_receipt.json` records the PLY identity, each camera, output hashes, and—when requested and available—RGB8 equality and maximum absolute difference against the frozen native images. The images are native model renders, **not ground-truth photographs**. The wrapper reuses the byte-identical recorded adapter and checks the seven decoded fields; its CPU/download checks are new release checks, while the GPU/native-equivalence evidence is inherited from the existing model delivery, not a new training or rendering run.

## 4. Model identities and reproducibility scope

| Scene | Completed-model version |
| --- | --- |
| cube | PracticalSurface + 500 |
| bag | S12 v4 |
| car | S13 + ColorConsistency1500 |
| cone_red | ConnectedSurface + 500 |
| cone_yellow | ConnectedSurface + 500 |
| doppelherz | PracticalSurface + 500 |
| fruits | Coverage + ColorPolish500 |
| garden_toys | Corrected E1 + DGH500 |
| redbull | S13 + LocalColor1000 |
| toys | S13 + LocalColor1000 |
| truck | S13 |

These scene-specific historical versions reproduce the released state by loading the PLY. They are not all terminals of the same fresh training recipe. Nine Removed models are not direct ancestors of the corresponding completed models; fruits and garden_toys retain their separately recorded relationships. Historical S12/S13 teacher fitting and visible seams, residual fragments and stretched structures remain disclosed in the per-scene metadata. This gallery is not a controlled same-parent causal comparison or a new benchmark table.

For training from raw inputs, follow [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md) or the fixed [garden_toys walkthrough](GARDEN_TOYS.md). The measured raw-input profile is `E1_DGH_Visual-v1`; the gallery PLYs preserve their scene-specific saved states. [MODEL_CARD.md](MODEL_CARD.md) identifies those states and [VALIDATION.md](VALIDATION.md) records the measured training example.

The optional 18-scene/54-terminal `GraftGS-Visual-20261130-v4` catalog described in [SNAPSHOT_REPRODUCTION.md](SNAPSHOT_REPRODUCTION.md) is a different collection. Its external dependency archive is not supplied by these 22 PLYs.

## Terms and acknowledgements

Project-owned contributions follow [LICENSE](LICENSE). Component-specific terms and original authorship remain in [THIRD_PARTY.md](THIRD_PARTY.md). This release does not relicense the Inpaint360 dataset, redistribute its original training/test photographs, or include pretrained Point-MAE/VGG weights. Those inputs remain with their original providers.
