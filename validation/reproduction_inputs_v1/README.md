# Reproduction inputs

Use [GARDEN_TOYS.md](../../GARDEN_TOYS.md) for the fixed raw-input example and [FRESH_REPRODUCTION.md](../../FRESH_REPRODUCTION.md) for the complete installation and training commands.

| Directory | Contents |
| --- | --- |
| `garden_toys_fresh/` | Fixed 116-view configuration, ordered inputs, reference identity, budgets and weight/environment locks |
| `public_inputs/` | 116 corrected binary garden_toys masks |
| `dataset_manifests/` | Exact ordered RGB identities and train/test roles for the 11 registered scenes |
| `tools/` | Read-only mask and RGB verification |

```bash
python validation/reproduction_inputs_v1/tools/verify_inputs.py --masks-only
python validation/reproduction_inputs_v1/tools/verify_inputs.py --dataset-root /path/to/inpaint360
```

The second command checks 116 masks and 116 training/reference RGB files. Obtain the original photographs from the official source in [dataset_sources.json](dataset_sources.json), keeping their byte identities. The dataset root contains `garden_toys/images`. Reference `test_IMG_2367.JPG` is the 116th training input, with camera ID `test_IMG_2367`, and is separate from the 25-name test list.

For optional identity verification of all 1,502 registered RGB files:

```bash
python validation/reproduction_inputs_v1/tools/verify_inputs.py --dataset-root /path/to/inpaint360 --all-scenes --include-tests
```

Omit `--include-tests` to check 1,088 training/reference RGB files. The verifier checks the 116 included masks in every mode. It checks file size, SHA256, dimensions and binary mask values without changing data. The 33 historical camera-file records are metadata; this command verifies RGB/masks, while fresh training estimates its own cameras.

`manifest.json` inventories the files in this directory. The repository-wide `SHA256SUMS.json` covers the source and included inputs. Source origins are in the repository's [third-party references](../../THIRD_PARTY.md). See [public_inputs/NOTICE.txt](public_inputs/NOTICE.txt) and [PROJECT_SOURCE_LICENSE.txt](PROJECT_SOURCE_LICENSE.txt) for input/contribution terms.
