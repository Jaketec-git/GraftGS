# Reproduction routes

| Task | Guide |
| --- | --- |
| Download and render the 11 published Inpaint360 scenes | [NATIVE_MODELS.md](NATIVE_MODELS.md) |
| Run the fixed raw-input garden_toys example | [GARDEN_TOYS.md](GARDEN_TOYS.md) |
| Train a new scene from RGB, masks and a supplied reference | [FRESH_REPRODUCTION.md](FRESH_REPRODUCTION.md) |
| Use an existing registered refinement snapshot | [SNAPSHOT_REPRODUCTION.md](SNAPSHOT_REPRODUCTION.md) |

The source checkout includes the general scene pipeline and native CUDA backend. Its installer builds the local components, with source attribution and terms in [THIRD_PARTY.md](THIRD_PARTY.md). Inputs, configurations and source identities are recorded for each new run.

The raw-input example and the downloadable native gallery are separate reproduction routes. [VALIDATION.md](VALIDATION.md) records the measured example; [MODEL_CARD.md](MODEL_CARD.md) identifies the saved gallery states and their provenance. Keep the source checkout used for a run with its receipts when continuing an existing experiment.
