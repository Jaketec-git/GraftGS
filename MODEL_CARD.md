# Historical model snapshot

This card covers the optional historical archive. The primary raw-input profile and its completed one-scene validation are documented in README.md and VALIDATION.md. The fresh route does not require these historical parents.

**Identifier:** GraftGS-Visual-20261130-v4  
**User accepted for open-source preparation:** 2026-12-01  
**Status:** local draft; not publicly released.

Inpaint360: bag, cube, doppelherz, garden_toys, car, cone_red, cone_yellow, fruits, redbull, toys, truck.  
360-USID: carton, cone, cookie, newcone, plant, skateboard, sunflower.

The parent is Ours-Visual-v1-20261130. Every new variant independently starts from the exact complete accumulated parent; no previous adopted geometry, opacity, color overlay or patch is discarded. The original parent remains available as `Current`.

## Actual observations

Some bag and USID cone/cookie/newcone/skateboard views show clearer texture. Seams and patch outlines remain. Cube and truck candidates have more conspicuous boundaries in reviewed views. Car, garden_toys and both Inpaint360 cones retain structural fragments or stretching. Fruits and several other scenes show only small changes; sunflower changes little. Increasing Gaussian capacity or allowing material changes is not consistently superior to color-only fitting.

The user is satisfied with the visual round as a whole. That acceptance does not establish a uniformly better benchmark result or select one of the three variants for every scene. All variants are recorded explicitly.

## Training and protection

Each new checkpoint has 1,000 updates, seed 0, using one legal reference and eight original training background views. Fixed source masks, selected identities and frozen-field checks are retained. No test GT RGB was read during this round, no new benchmark evaluation was run, and no new image PP was applied.

The capacity arm added 745,964 points across 18 scenes (20–48,000 per scene). New centers lie on the current estimated source tangent planes within FP32 construction accuracy; this is not evidence that every original or new Gaussian lies on the true scene surface. Centers and rotations were fixed during optimization.

Frozen nonselected Gaussian parameters do not imply identical background pixels: recorded maximum RGB component changes in checked original training background reached 0.333873; outside the dilated contribution region the maximum was 0.00120591.

## Historical differences

The parent collection includes S12/S13, corrected E1+DGH and later adopted per-scene repairs. Six USID parents include the hard-plane stage; sunflower retains a DGH-derived parent. Some parents were fitted to PP teachers. This collection must not be presented as identical end-to-end training for every scene or as a replacement for the formal paper baseline.

## Verification limits

All 54 compact terminals passed seven-field CPU and GPU checks and 162 exact native-render reload comparisons. All 18 three-view boards, four complete fruits views and eight overview boards were visually reviewed. Not every test view was manually reviewed. Historical native images available for 33 parent views matched decoded RGB; unavailable old PNGs were not claimed as verified.

This package records the visuals and reproducible checkpoints, not an independently validated commercial product, a geometric ground-truth reconstruction, or a new benchmark claim.
