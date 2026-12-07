Current supported raw-input commands are in the repository root README.md. The following is archival context; do not use it as the current installation guide.

# Frozen algorithm reference

The three Python files in this directory are byte-identical to the completed experiment. Their SHA256 values are in `provenance/source_fingerprints.json`.

- `trial_worker.py`: selection, thin-Gaussian construction, parameter bounds, losses, fitting, compact saving and native verification.
- `geometry_cameras.py`: actual COLMAP camera construction without decoding held-out RGB.
- `legacy_frequency.py`: Gaussian filter implementation; this final round uses its sigma-2 blur for reference high-pass supervision.

The worker imports a machine-specific experiment runtime (`science_common`) and the historical Gaussian renderer. Those dependencies are not supplied as a portable training environment in this draft. Do not execute the archival worker as a public training entry point. The supported draft command is CPU checkpoint verification in `tools/reconstruct.py`.

This archive is included to identify the actual algorithm used, not to imply that all previous stages have already been packaged for a clean public installation.
