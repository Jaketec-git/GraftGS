# GraftGS interactive preview assets

These browser derivatives support the [GraftGS project page](https://jaketec-git.github.io/GraftGS/).
They are separate from the Pages deployment to keep the document and video page small.
Cube reuses its existing published files; this branch contains the other ten scene pairs.

All source Gaussian points and degree-3 spherical harmonics are retained. Native filter_3D is
baked into scale and opacity using the supplied native activation equations. Geometry, SH,
color, rotation and opacity are quantized for display. Small opacity values can round to zero.
These are **approximate browser previews**, not pixel-exact native CUDA renders.
No crop, point selection, model recentering, new training or retouching was applied.

The manifest records source hashes, point counts, download-part hashes and quantization errors.
Download parts are consecutive pieces of one gzip stream, not separate models.
The project page pins an immutable commit and loads only the selected scene.

Historical Removed models are not direct ancestors of After in nine scenes; this is a visual
comparison, not a controlled common-start ablation. Historical teacher fitting and artifacts
are retained. Per-scene provenance and cameras are available on the project page.

These preview assets are not a source-code release. The scientific code release is forthcoming.
