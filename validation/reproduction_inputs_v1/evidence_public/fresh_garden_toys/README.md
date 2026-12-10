# Fresh garden_toys validation

`complete.json` records the passed raw-input run. `stages.json`, `inputs.json`,
`calibration.json`, `audit_summary.json`, `model_reads.json`, `resources.json`
and `curves.json` provide the measured execution and provenance. The independent
reconstruction receipt is copied without changing its bytes. Private path prefixes
are removed from derived public summaries; their original receipt hashes remain.

The 116 training names explicitly include the legal reference camera
`test_IMG_2367`; other held-out test images are excluded. RGB, masks and reference
pixels are external inputs, not redistributed here. `scene.template.json` preserves
the executed camera list/profile and replaces only the input/weight paths with
editable placeholders. The three inspection views were fixed before training:
`IMG_2252`, `IMG_2309`, `IMG_2366`.

`executed_source_lock.json` identifies 851 unchanged executed source/config files.
`visual_review.json` records ten actually inspected native images and remaining
artifacts. Completion of the execution path is not an image-quality guarantee.
See ../../VALIDATION.md for timing, preserved preparation errors and GPU-backend scope.
