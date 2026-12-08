# GraftGS — Inpaint360 results and interactive Cube

Live page: https://jaketec-git.github.io/GraftGS/

The muted automatic scene tour and thumbnail selection display all 11 scenes as synchronized four-panel videos. Cube also has an on-demand, real WebGL2 Gaussian-splat viewer. The panel order is Original (top left), Ground truth (top right), Removed (bottom left), and GraftGS (bottom right). Desktop and mobile retain this same layout. Playback, seeking, full screen, scene switching, and the Auto tour toggle remain available.

Original is the original scene Gaussian reconstruction rendered before object removal, not an object-present photograph at the test camera. GT uses actual object-free test photographs. Each video contains three real, shared camera views held for 64 frames each, at 24 fps (192 frames / 8 seconds). All four panels cut together at frames 64 and 128. The older interpolated camera path must not be mixed into these clips. The video path is not a seamless loop.

## Cube 3D

Choose **Explore Cube in 3D** to load the three complete models. Drag any model panel to orbit, scroll or pinch to zoom, and Shift-drag/right-drag to pan. Arrow keys, +/−, and R provide keyboard alternatives. All three model cameras share the same pose and field of view. The GT photograph remains fixed while orbiting. View 1–3 restore a supplied real camera and its matching GT photograph; no arbitrary-view GT reconstruction is implied. Selecting another scene returns to video, and re-entering 3D reuses the loaded models.

The models have 921,817 / 745,997 / 973,970 points (Original / Removed / GraftGS). Separate GRAFTGS1 web derivatives total 114,780,138 bytes, versus 665,734,236 bytes of native source PLYs. Model download/decompression runs in a worker only after entering 3D. A progress indicator, cancellation, and retry are provided. The existing video remains the fallback. Rendering runs on demand and pauses while the viewer is hidden. Raw source PLYs are not published.

The GRAFTGS1 format stores gzip-compressed, Morton-ordered 256-point geometry blocks, 11/10/11-bit local positions and log scales, normalized smallest-three quaternions, 8-bit DC color/opacity, and all 45 degree-3 SH coefficients with symmetric per-coefficient ranges. No points are explicitly omitted. Quantization can round very small opacities to zero; this is a lossy browser derivative. The supplied filter_3D is baked into scales and opacity before compression. The rendering adapter preserves zero additional covariance blur, the native determinant correction, SH signs/order, alpha cap/threshold, black background, and existing RGB coding without tone mapping. WebGL sorting, footprint bounds, precision, and quantization differ from CUDA; native pixel equivalence is not claimed. Source/model hashes, conversion bounds, camera matrices, and provenance are recorded in assets/cube-3d/manifest.json.

PlayCanvas 2.24.3 is vendored under its MIT license in assets/vendor. It is loaded only for 3D. The renderer does not use a third-party hosted viewer or require a runtime CDN.

One packed MP4 ensures synchronization and progressive byte-range loading. Web copies use 960-pixel-wide panes, equal Lanczos scaling, H.264 CRF 23, faststart, and keyframes at each view transition. WebP posters and lazy thumbnails keep initial loading small. A viewport-sized video frame preserves the full image and correct label positions, including in full screen. Only the selected scene video is requested. Original public handoff files remain unchanged under assets/results/inpaint360-fourgrid; private handoff material is excluded.

Fruits and Garden toys use the corrected deletion model upstream of the After base. The other nine scenes use matching independent historical deletion models, not the direct ancestor of GraftGS. This is a visual comparison, not a common-initialization controlled comparison. Historical teacher fitting, reconstruction differences, and visible artifacts are disclosed in the per-scene metadata and collapsed result details. No scientific models, masks, training, or original handoff media were changed for this website update.

## Check and preview

No npm dependencies or framework are required.

```sh
node tools/check.mjs
node tools/preview.mjs
node tools/build.mjs
```

The checker verifies the public handoff manifest, composed video hashes, four-panel contract, exact source sequence, web model sizes/hashes, paths and page targets. The local preview supports both / and /GraftGS/ and HTTP byte ranges. The build copies public assets into dist/.

## Publication

The dedicated gh-pages branch of Jaketec-git/GraftGS, root folder, is the active GitHub Pages source. Publish the reviewed build with a normal non-force push of HEAD:refs/heads/gh-pages. Keep the publication checkout's .gitattributes rule '* -text' to preserve source metadata bytes. Never upload private handoff materials or credentials. Scientific code release work remains separate.
