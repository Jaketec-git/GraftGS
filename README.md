# GraftGS — Inpaint360 four-panel results

Live page: https://jaketec-git.github.io/GraftGS/

The existing muted automatic scene tour and thumbnail selection now display all 11 scenes as synchronized four-panel videos. The panel order is Original (top left), Ground truth (top right), Removed (bottom left), and GraftGS (bottom right). Desktop and mobile retain this same layout. Playback, seeking, full screen, scene switching, and the Auto tour toggle remain available.

Original is the original scene Gaussian reconstruction rendered before object removal, not an object-present photograph at the test camera. GT uses actual object-free test photographs. Each scene contains three real, shared camera views held for 64 frames each, at 24 fps (192 frames / 8 seconds). All four panels cut together at frames 64 and 128. The older interpolated camera path must not be mixed into these clips. The path is not a seamless loop, and this is not a free-view 3D viewer.

One packed MP4 ensures synchronization and progressive byte-range loading. Web copies use 960-pixel-wide panes, equal Lanczos scaling, H.264 CRF 23, faststart, and keyframes at each view transition. WebP posters and lazy thumbnails keep initial loading small. A viewport-sized video frame preserves the full image and correct label positions, including in full screen. Only the selected scene video is requested. Original public handoff files remain unchanged under assets/results/inpaint360-fourgrid; private handoff material is excluded.

Fruits and Garden toys use the corrected deletion model upstream of the After base. The other nine scenes use matching independent historical deletion models, not the direct ancestor of GraftGS. This is a visual comparison, not a common-initialization controlled comparison. Historical teacher fitting, reconstruction differences, and visible artifacts are disclosed in the per-scene metadata and collapsed result details. No scientific models, masks, training, or original handoff media were changed for this website update.

## Check and preview

No npm dependencies or framework are required.

```sh
node tools/check.mjs
node tools/preview.mjs
node tools/build.mjs
```

The checker verifies the public handoff manifest, composed video hashes, four-panel contract, exact source sequence, paths and page targets. The local preview supports both / and /GraftGS/ and HTTP byte ranges. The build copies public assets into dist/.

## Publication

The dedicated gh-pages branch of Jaketec-git/GraftGS, root folder, is the active GitHub Pages source. Publish the reviewed build with a normal non-force push of HEAD:refs/heads/gh-pages. Keep the publication checkout's .gitattributes rule '* -text' to preserve source metadata bytes. Never upload private handoff materials or credentials. Scientific code release work remains separate.
