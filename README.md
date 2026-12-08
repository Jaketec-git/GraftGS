# GraftGS — Inpaint360 results

Live page: https://jaketec-git.github.io/GraftGS/

The page contains only result videos and their scene selector. All 11 Inpaint360 scenes are available in a muted automatic tour. Clicking a thumbnail starts that scene. Disabling Auto tour repeats the selected eight-second clip; paths restart with a visible camera cut, not a seamless loop.

One progressive MP4 is attached at a time. GitHub Pages supports HTTP byte ranges, so playback does not wait for a complete Blob download. Web copies retain the source dimensions, 24 fps, 192 frames and paired camera paths, with H.264 CRF 24 compression and faststart. Native PNGs, original MP4s, per-scene metadata and the source manifest remain unchanged. Lightweight WebP thumbnails load lazily. Offscreen or hidden-tab playback pauses; the viewer can pause at any time. Browsers that reject autoplay receive a visible Play button.

On desktop, Before and After appear side by side. On mobile, a canvas stacks the two halves of the same decoded frame vertically, retaining synchronization. These are recorded camera trajectories, not a free-view 3D viewer. No scene model or WebGL renderer is included yet.

Before means the actual scene after target removal and before completion. Fruits and Garden toys use the corrected deletion model upstream of the After base. The other nine scenes use matching independent historical deletion models, not the direct ancestor of After. These are visual displays, not common-initialization controlled comparisons. Historical teacher fitting and per-scene adopted versions are retained in the result details and metadata; artifacts are not retouched.

## Check and preview

No npm dependencies or framework are required.

```sh
node tools/check.mjs
node tools/preview.mjs
node tools/build.mjs
```

The checker verifies all 11 source/derivative hashes, required paths, paired dimensions, autoplay attributes and the core size budget. Inspect actual playback and responsive layout before publishing. `tools/preview.mjs` serves both `/` and `/GraftGS/` with HTTP Range support. `tools/build.mjs` copies only public files into `dist/`.

## Publication

The dedicated `gh-pages` branch of `Jaketec-git/GraftGS`, root folder, is the active Pages source. Copy reviewed `dist/` content into the existing publication checkout, commit, then non-force push `HEAD:refs/heads/gh-pages`. Preserve `.gitattributes` with `* -text` so source manifests remain byte-identical. Do not upload `_local_only`, experiment scripts, credentials or model files. This website deployment does not publish the scientific code release.
