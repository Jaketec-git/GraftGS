# Third-party sources and notices

This release preserves the actual implementations used by the validated run.
The project owner confirmed permission for the retained contributions on
2026-12-07. Each component retains its own terms; the bundle is not relicensed
as MIT or Apache-2.0.

| Component | Source / identity | Applicable notice |
| --- | --- | --- |
| GPGS and retained adaptations | [GPGS](https://github.com/yongjoon99/GPGS), revision `c166832667d9478493b3021e6f0ef10a52036d28` | Original headers, component licenses and owner-confirmed authorization for retained additions |
| Gaussian rasterizer / simple-knn | GPGS backend following [RaDe-GS](https://github.com/HKUST-SAIL/RaDe-GS) | `third_party/gaussian-splatting/LICENSE.md`, source-root notices; research/non-commercial |
| Point-MAE | [Point-MAE](https://github.com/Pang-Yatian/Point-MAE) | `third_party/point-mae/LICENSE`, `vendor/gpgs_base/Point-MAE/LICENSE`; MIT |
| PointNet2 | [Pointnet2_PyTorch](https://github.com/erikwijmans/Pointnet2_PyTorch) | `vendor/pointnet2/UNLICENSE` |
| KNN_CUDA 0.2 | Retained source wheel, SHA in `third_party/knn-cuda/ORIGIN.json` | Authorship in wheel; `third_party/knn-cuda/UPSTREAM_KERNEL_LICENSE.md` (CC BY-NC-SA 3.0 for original kernel), `NOTICE.md` |
| FDL | [FDL](https://github.com/eezkni/FDL), revision `359568ac1fe6589793c65b075624b98e3a4f196e` | `third_party/fdl/NOTICE.md`, `LICENSE`; MIT declared by official metadata |
| lpips-pytorch | [lpips-pytorch](https://github.com/S-aiueo32/lpips-pytorch) | `third_party/lpips-pytorch/LICENSE`, vendored copy; BSD-2-Clause |
| LPIPS / PerceptualSimilarity | [PerceptualSimilarity](https://github.com/richzhang/PerceptualSimilarity) | `third_party/perceptual-similarity/LICENSE`; BSD-2-Clause |
| GLM and other nested sources | Retained nested dependencies | Their original source headers and license/copying files |

`provenance/backend.lock.json` records backend source fingerprints. The validated
installation matched 251 relevant installed backend source files. Compiled
binary identities describe the tested environment, not guaranteed cross-compiler
bitwise reproducibility. Vendored extensions are built in the new environment.

The bundled KNN wheel contains Python/C++/CUDA source, not a compiled CUDA
binary. It remains byte-identical to the validated wheel. Its original download
URL was unavailable on 2026-12-04; the README installer verifies the included
copy before creating an environment instead of substituting another project.

Point-MAE and VGG19 generic pretrained weights remain external and SHA-pinned in
`configs/fresh_dependencies.json`. LPIPS/AlexNet weights retain their publishers'
own terms. Original dataset images and supplied references are external; this
repository grants no separate redistribution rights to those assets.

Five unused upstream example/debug paths remain byte-pinned in
`provenance/upstream_legacy_paths.json`; they are outside the fresh entrypoints.
The source scan permits only those exact path exceptions and no credentials.
`provenance/publication_audit.json` records file-origin comparisons and notices.
