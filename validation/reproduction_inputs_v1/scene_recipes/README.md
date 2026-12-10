# Historical gallery recipes

These are provenance records for the 11 published gallery models. All retain `raw_end_to_end_reproduced_by_this_package: false`. They identify historical stages and dependencies, but do not provide complete portable retraining chains. The complete fresh example is documented in [GARDEN_TOYS.md](../../../GARDEN_TOYS.md).

| Scene | Published gallery state | Records |
| --- | --- | --- |
| `cube` | PracticalSurface + 500 | [English notes](cube/commands.txt), [recipe](cube/recipe.json) |
| `bag` | S12 v4 | [English notes](bag/commands.txt), [recipe](bag/recipe.json) |
| `car` | S13 + ColorConsistency1500 | [English notes](car/commands.txt), [recipe](car/recipe.json) |
| `cone_red` | ConnectedSurface + 500 | [English notes](cone_red/commands.txt), [recipe](cone_red/recipe.json) |
| `cone_yellow` | ConnectedSurface + 500 | [English notes](cone_yellow/commands.txt), [recipe](cone_yellow/recipe.json) |
| `doppelherz` | PracticalSurface + 500 | [English notes](doppelherz/commands.txt), [recipe](doppelherz/recipe.json) |
| `fruits` | Coverage + ColorPolish500 | [English notes](fruits/commands.txt), [recipe](fruits/recipe.json) |
| `garden_toys` | Corrected E1 + DGH500 | [English notes](garden_toys/commands.txt), [recipe](garden_toys/recipe.json) |
| `redbull` | S13 + LocalColor1000 | [English notes](redbull/commands.txt), [recipe](redbull/recipe.json) |
| `toys` | S13 + LocalColor1000 | [English notes](toys/commands.txt), [recipe](toys/recipe.json) |
| `truck` | S13 | [English notes](truck/commands.txt), [recipe](truck/recipe.json) |

Each scene includes ordered training/test lists, `recipe.json`, `dependencies.json`, historical stage configurations and `delivered_models.json`. The English command notes explicitly distinguish historical aliases from executable public commands. Download/render the complete terminal PLY using [NATIVE_MODELS.md](../../../NATIVE_MODELS.md); no missing historical checkpoint is silently substituted.

Nine historical Removed models are not direct ancestors of the completed models. Historical PP teachers and their training camera roles remain disclosed. The fresh garden_toys run uses newly estimated cameras and is not a pixel-identical reconstruction of its gallery model. No benchmark scores or new training results are produced by this package.
