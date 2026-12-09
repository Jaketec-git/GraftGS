# GraftGS project page

Live page: https://jaketec-git.github.io/GraftGS/


## Paper presentation

The project page follows a centered research-page layout inspired by AuraFusion360. It includes the title, the seven authors and two affiliations supplied by the user, the main manuscript pipeline, abstract, three method stages, qualitative comparisons, two switchable benchmark tables and visual ablations. The GitHub link points to Jaketec-git/GraftGS and states that the code release is planned. No acceptance venue, author homepage, equal-contribution marker or citation identifier is invented. The Paper overview link leads to the abstract; the supplied review PDFs are not deployed.

The five figures are cropped from the supplied main manuscript and rendered with Poppler at 300 DPI. Responsive WebP display derivatives are loaded lazily, with the pipeline prioritized. Full-resolution lossless WebP figures open in a keyboard-accessible dialog. The image provenance, source PDF SHA and reported Table 1 values are in assets/paper/provenance.json and benchmarks.json. The supplementary manuscript was reviewed for context; this layout uses the main manuscript figures and scores.

Reported benchmark numbers are transcribed from the manuscript, not recomputed from the independently documented display models below. Existing provenance details remain visible in their expandable sections.

The video tour makes its first media request when Results approaches the viewport. Once started, the existing nine-second, nine-camera tour continues normally; it retains scene selection, playback controls, full screen, retry and all 11 scenes. All 11 scenes also have a two-model synchronized interactive comparison, opening from one initial view with continuous free navigation.

Two independent result sections are visible on the same page:

- The upper video carousel displays all 11 scenes in four synchronized panels: Original / Ground truth / Removed / GraftGS. Every 9-second video includes nine real test views, held for exactly one second each. The nine source-list indices are round-half-up(i*(N-1)/8) for i=0..8, retaining the first and last camera. All 11 scenes use nine distinct cameras; Toys uses all nine available views. This is uniform spacing in the original list, not guaranteed equal physical viewing angles. A single packed MP4 keeps all four panels synchronized, and the indicator uses the presented frame timestamp and per-scene cut boundaries. The tour advances automatically on the video ended event and wraps after scene 11. Playback is muted and inline, with pause, manual selection, retry and full screen. The selected packed MP4 is downloaded first, then the next scene is prepared while it plays; a WebP poster is shown until the first decoded frame.
- The lower section lets visitors choose any of the 11 Removed/GraftGS pairs as a real WebGL2 Gaussian-splat comparison. Desktop uses two columns and mobile uses two rows. Changing a video scene never changes or resets the 3D viewer.

Original is a reconstruction rendered before object removal, not an object-present photograph at the test camera. GT is a real object-free photograph. The original full-view source videos remain unchanged and linked, containing all 414 delivered test cameras over 8 seconds per scene. The current nine-view web tours select from those original three synchronized source streams, then hold each selected frame for 24 frames at 24 fps, totaling 216 frames and 9 seconds. The public camera_sequence.json records the source indices, camera IDs, source frame numbers and new frame ranges. All four panels cut together; capture gaps are preserved, with no continuous or seamless orbit claim. They are available in the video section's source links. This website update composes only the new delivered videos and first-view images into web derivatives. It performs no scientific rendering, training, synthetic GT generation, video interpolation or model changes.

## Interactive scenes

Choose a scene and click **Load interactive comparison**. Only that scene's Removed and GraftGS models are downloaded. Downloads range from 71.5 MB (Cube) to 397.1 MB (Red cone); the size is shown before opening 3D. Switching an open viewer cancels pending requests and releases its graphics resources before loading the next scene. Desktop is recommended for the larger complete models.

The complete collection contains 44,943,109 points across 22 web models. Cube reuses its two previously reviewed derivatives byte for byte. The other twenty derivatives come from the locked 2026-12-09 native delivery, retaining all 43,223,142 source points. No raw PLY is requested by the browser. The historical Original Cube model remains in its prior asset package and is not requested.

Drag either panel to orbit, scroll or pinch to zoom, and Shift-drag/right-drag to pan. Arrow keys rotate; Shift-arrow keys pan; +/− zoom. Each scene opens from its first real reference camera. Reset view or R returns to that initial pose after free navigation; there is no numbered viewpoint selector. Both camera transforms and fields of view remain identical. The complete camera records remain in the source metadata. Camera targets are estimated optical-axis intersections, not measured hole centers; model coordinates are never independently centered or scaled. There is no arbitrary-view GT panel. Real GT remains in the four-panel video gallery.

Model download, SHA-256 integrity checks and decompression run in a worker after the user opens 3D, with progress, cancellation and retry. Rendering is on demand and inactive when the 3D section is off screen. Large scene pairs use a lower display resolution while retaining every point. The video tour advances when playback ends, pauses in a hidden browser tab, and keeps its own selected scene. Neither section switches the other section's mode.

The loader fetches up to two verified parts concurrently and keeps a best-effort 512 MiB least-recently-used browser cache. Completed chunks can be reused after cancelling or revisiting a scene; they are checked again before decoding. Only one model is expanded into CPU memory at a time, with the next expansion waiting for the previous GPU upload. Model bytes, precision and rendering are unchanged by this loading update. Storage denial falls back to normal downloads.

The tour uses the original 24 fps H.264 clips listed in assets/playback.json. Each complete nine-second file is downloaded and SHA-256 checked before it is attached to the video element through a local Blob URL. This prevents slow network transfers from stalling playback at individual camera cuts. One next scene is prepared while the current scene plays. A 32 MiB memory cache and best-effort 128 MiB persistent cache reuse completed videos across loops and visits. A slow connection can still require a wait before a scene starts, but the current scene does not stream over the network while playing. The same nine real camera positions, one-second holds, resolution and four synchronized panes are retained. The earlier AV1 alternatives remain in the local source archive and Git history, and are excluded from the active Pages deployment. Playback and next-scene prefetch stop when the video leaves the viewport; prefetch also stops during 3D downloads.

The GRAFTGS1 format retains all points and all 45 degree-3 SH coefficients, using gzip transport and quantized geometry/color/opacity. Very small opacities can round to zero. The native filter_3D is baked into scales and opacity. The rendering adapter uses zero extra covariance blur, the native determinant correction, SH ordering/signs, alpha cap/threshold, black background and RGB coding with no tone mapping. Browser quantization, sorting and rasterization differ from CUDA; pixel equivalence is not claimed. The scene index and per-scene source fingerprints, compression details, provenance and cameras are in assets/interactive/.

PlayCanvas 2.24.3 is vendored with its MIT license. No external hosted viewer is needed. Raw source PLYs and private handoff material are excluded. New model data is loaded from an immutable commit of the same GitHub repository, on the codex/interactive-assets-20261209 resource branch. Its 48 MiB transport parts form one gzip stream per model and are checked individually before decompression. This keeps approximately 2.04 GB of new model bytes out of the Pages deployment; first page load does not request them.

Fruits and Garden toys use the corrected deletion model upstream of the After base. The other nine scenes, including Cube, use matching independent historical deletion models, not the direct ancestor of GraftGS. These visual comparisons are not common-initialization controlled experiments. Historical teacher fitting, reconstruction differences and residual artifacts remain disclosed. No scientific model or mask changed.

## Check and preview

No npm dependencies or framework are required.

```sh
node tools/check.mjs
node tools/preview.mjs
node tools/build.mjs
```

The checker verifies public handoff hashes, preserved source media, the four-panel video and two-model 3D contracts, assets, syntax and page targets. Browser QA covers the automatic video sequence, independent controls, linked camera movement, responsive layout and real WebGL rendering. The preview supports /GraftGS/ and HTTP byte ranges. The build copies public assets into dist/.

## Publication

The dedicated gh-pages branch of Jaketec-git/GraftGS, root folder, is the GitHub Pages source. Publish the reviewed build with a normal non-force HEAD:refs/heads/gh-pages push. Preserve the publication checkout's .gitattributes rule '* -text'. Scientific code release work remains separate.

The active nine-second video package is assets/results/inpaint360-nine-views. It reuses the existing posters and links to the unchanged full source package in assets/results/inpaint360-multiview. Superseded two-panel, three-view and full-view packed web previews, plus the unused AV1 alternatives, remain in the local source archives and Git history. They are excluded from the current Pages build to reduce deployment size. The original, GT and Removed/GraftGS source clips, source images and camera metadata are preserved and remain linked from the page.
