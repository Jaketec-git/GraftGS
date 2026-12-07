# Historical snapshot code audit — 2026-12-01

This records the earlier snapshot audit. The subsequent complete raw-input execution is documented in VALIDATION.md; the limits below apply to reproducing the exact historical archive.

The reviewed snapshot is **GraftGS-Visual-20261130-v4**, not the original E1+DGH500 paper baseline. This audit does not change historical models, masks, metric tables or scientific worker sources. No code was pushed to GitHub.

## Findings and fixes

- The initial 24-file preparation was an artifact catalog and CPU reconstruction draft. It lacked portable rendering, final-stage training and evaluation entry points. The `graftgs` package now supplies these commands with explicit asset identity and output paths.
- Machine-specific paths were replaced by SHA-addressed dependencies. Missing or altered files fail instead of silently choosing another checkpoint. Content is rehashed on access; a timestamp-only cache was rejected by a regression test.
- The first adapter contained a duplicate `Snapshot.asset` method that shadowed the strict resolver. This was fixed before successful model validation. The failed source/logs are preserved outside the public package; no scientific result was produced by that failure.
- Runtime invariant checks use explicit errors, so optimized Python (`-O`) cannot disable them. Metadata listing and reconstruction do not import CUDA or the historical appearance network.
- The runtime no longer loads unrelated Point-MAE, appearance embeddings, topology training, simple-knn or historical data-loader orchestration. The actual renderer, filter compensation, point identities, masks and scientific arithmetic remain unchanged. Historical reference code is retained separately for traceability and is not imported during reproduction.
- Evaluation requires explicit camera pairing, dimensions, GT transformation, input hashes, terminal identity and historical teacher status. It rejects missing comparison views/scenes, differing masks/start references, per-view checkpoint switching and native/PP mixing within a variant. Empty regions are reported as missing, not zero error. Dataset aggregates remain separate.

## Comments and evaluation behavior

No instruction to inflate scores, conceal failures, steer a reviewer, replace GT or skip unfavorable views was found in the reviewed source/comments. Comments alone do not execute a metric change; the review therefore also traced the executable decoder, quantizer, masks, metric formulas and aggregation.

The active evaluator uses decoded RGB8, FP32 normalization followed by FP64 MSE, uniform 7x7 sample-covariance SSIM, and SHA-pinned LPIPS-Alex weights. Prediction resizing is prohibited. GT preprocessing is explicitly registered. Native rendering uses clamp and round-half-up RGB8 conversion. The evaluator applies no image postprocessing; explicitly labeled PP input can only be evaluated as a separate variant.

Historical PP-teacher and heterogeneous-parent disclosures were retained. Removing these statements would make the release less accurate, not more reproducible. No historical benchmark was recomputed or replaced in this audit. The CLI integration fixture is synthetic and is not a dataset score.

## Executed verification

| Check | Observed result |
| --- | --- |
| Final CPU regression suite | 22 passed |
| Model/input dependencies | 476 content hashes verified |
| Checkpoint reconstruction | 18 Current + 54 terminals; all seven fields exact, including under `python -O` |
| Portable native renderer | 9 models / 27 views, exact FP32 RGB and RGB8 against registered outputs |
| Independent CUDA rebuild | Built into a new target; public guarded CLI rendered an additional matching bag view; original installed extension unchanged |
| LPIPS implementation | 3 image-size pairs exactly match the recorded historical implementation |
| Training preparation | Inpaint360 bag and USID cone selections, supports and correspondences match the recorded worker |
| Update path | 2 discarded updates x 3 arms x 2 scenes; 12 total, finite gradients and frozen-field checks; no new terminal saved |
| Core source arithmetic | 15 Session methods have equal AST after only context/I/O-name and invariant-check conversion |
| Camera catalog | 414 Inpaint360 + 230 USID evaluation poses; original fixed display/reference cameras retained |
| CUDA source identity | 251 source files matched the recorded upstream revision |

The rebuilt CUDA binary has a different file hash, as expected for a different build, while the checked native image matches. This is not a guarantee for every compiler or GPU.

## Limits

The new runtime supports the final refinement stage from complete registered parents. A complete new 1,000-update training replay was not performed; smoke tests are not a substitute for a full retraining comparison. CUDA atomic backward accumulation can be nondeterministic. The isolated extension build reused the pinned Python/PyTorch environment; a wholly new machine/environment installation and GitHub-hosted CI have not been run.

The final-stage configuration and saved checkpoints are reproducible with the registered assets. A GitHub clone alone is not yet sufficient: permitted asset downloads and distribution terms remain unresolved. This snapshot does not reconstruct every heterogeneous historical parent from raw images. See REPRODUCING.md and THIRD_PARTY.md.

Machine-readable test counts and evidence hashes are in `provenance/code_audit_20261201.json`. No blanket project license or new default/best model is inferred by this audit.
