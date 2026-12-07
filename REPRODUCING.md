# Reproduction routes

## Start from images, masks and a reference path

Follow [README.md](README.md). This is the primary `E1_DGH_Visual-v1` workflow.
It estimates cameras, trains the initial scene and all subsequent stages, and
produces native terminal renders plus independent reconstruction receipts.
No historical scene terminal or scene-specific point index is required.

Raw imagery, target masks and the provided clean reference remain user inputs;
they are not distributed in the source repository. The two generic pretrained
weights have official download links and fixed SHA256 identities. Paths are
supplied through the generated private scene JSON. Camera split, reference
identity, mask polarity and resolution are explicit, not inferred from filenames
or copied from the old model catalog.

The demonstrated environment is Linux/Python 3.9/CUDA 11.8 with the specified
native backends. The current measured validation status is in
[VALIDATION.md](VALIDATION.md). This is one complete execution profile, not a
claim that all historical customized models have identical ancestry.

## Reconstruct the historical visual snapshot

[SNAPSHOT_REPRODUCTION.md](SNAPSHOT_REPRODUCTION.md) covers the separate
`GraftGS-Visual-20261130-v4` archive: 18 heterogeneous Current parents and 54
final refinement terminals. That route needs its registered external assets.
The snapshot catalog does not silently provide a parent to the fresh workflow.
Public asset hosting for that optional archive is separate from running a new
scene from raw inputs.

## Evidence and limits

Fixed seeds and pinned packages do not guarantee bit-identical CUDA retraining
across hardware and compilers. Per-run source locks, scalar logs, dependency
identities and independent reload/render checks identify what actually ran.
Do not select a checkpoint or repeat a scene until a preferred test score appears.

The guard requires exclusive access to an explicitly allocated GPU, at most the
two selected CPU cores, readable current-boot kernel logs, temperature checks and
at least 5 GiB free on root/output disks. It stops if those protections fail;
the installation does not modify shared drivers or existing environments.

Read [THIRD_PARTY.md](THIRD_PARTY.md) before public distribution. Source-code
execution validation does not establish redistribution rights for inherited
code, dataset images or reference images.
