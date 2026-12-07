# Raw-input reconstruction

The complete command sequence is maintained in [README.md](README.md), sections
1–5. Start there; this page explains the dependency boundary.

`E1_DGH_Visual-v1` accepts raw training RGB images, binary target masks and a
provided clean reference path plus its training-camera ID. The reference is
already aligned to that camera; this package does not generate or register it.
Two generic pretrained weights (Point-MAE and VGG19) are SHA-pinned.

COLMAP derives fresh cameras and sparse initialization. The workflow then trains
the initial Gaussian scene, deletes the target, completes depth, constructs
projected supervision, runs E1 and DGH500, and independently runs the three final
visual-refinement arms. Historical scene PLYs, color overlays and point identities
are not accepted as fresh inputs. New N identities and surface graphs come from
this run's own geometry.

Each stage retains its commands, source identities, output SHA256 records and
actual file-open traces. A Python audit hook refuses unregistered external model
reads; the final audit separately checks native `open`/`openat` traces, including
Open3D/C++ reads. Only the two declared generic pretrained weight files may be
external model inputs. Original RGB/masks/reference hashes are rechecked at the
end. Intermediate models newly created inside the run are expected dependencies.

Terminal verification runs in an independent process. It reconstructs all seven
Gaussian parameter fields from the new E1 model and each compact delta, then
compares fixed native renders against the original saved terminal renders.
The dependency chain must remain available; a small color-delta file is not
a self-contained Gaussian scene.

See [VALIDATION.md](VALIDATION.md) for the measured status. A source tree or a
successful import test alone is not evidence that the complete scene has run.
