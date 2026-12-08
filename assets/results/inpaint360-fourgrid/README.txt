Inpaint360 four-pane media — discrete real cameras

Use this complete folder as one version. Do not combine its original.mp4 or gt.mp4 with the older smooth comparison.mp4.
Each scene: original.mp4 (Original), gt.mp4 (Ground truth), comparison.mp4 (left Removed / right GraftGS).
All three video files: 192 frames, 24 fps, 8 seconds, hard camera cuts at frames 64 and 128. The four logical panes use the same exact camera in every frame. This is a three-pose slideshow, not a smooth orbit or seamless loop.
Native first-frame PNGs: original.png, gt.png, before.png, after.png.
Original is a native render of the original pre-deletion Gaussian reconstruction, NOT an object-present photograph at this held-out camera. Ground truth is a real clean-scene test photograph, resized to frozen resolution2. No generated or warped photograph substitutes for GT.
The previous smooth trajectory has real GT only at frames 0, 96, 191; its other 189 interpolated poses lack exact real GT in the registered camera list. These three real anchors are used here, each held for 64 frames.
Removed and GraftGS reuse all 66 previously accepted native keyframes byte for byte. GraftGS versions, visible residuals and historical PP-teacher provenance remain unchanged. No new image PP, training, masking, exposure changes or local corrections.
Important lineage: most Removed checkpoints are matching historical deletion reruns, not the direct ancestor of GraftGS. Read scene metadata for the exact source limitation; this is not a controlled common-initialization ablation.
Only this public folder belongs on the website. The sibling _local_only folder contains private source locations and audit material and must not be deployed.
