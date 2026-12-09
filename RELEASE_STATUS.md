# Release status

- Repository: https://github.com/Jaketec-git/GraftGS; source branch: `main`.
- Native release: `inpaint360-native-v1` — 11 scenes, 22 complete FP32 PLYs, 99 camera poses and 66 native reference PNGs.
- Training source base: version 0.3.0, `E1_DGH_Visual-v1`, verified commit `d84c5cdb0cf219882634aece7aadc69251cb7020`.
- Existing scientific implementation and native render adapter remain unchanged. New code covers downloading, checksummed model loading and a rendering command wrapper; documentation and public metadata are updated.
- Publication authorization was confirmed on 2026-12-07; model upload was requested on 2026-12-10. Original authorship and component terms remain in LICENSE and THIRD_PARTY.md.
- Completed raw-input execution: one garden_toys scene, with independent terminal/native reload evidence in VALIDATION.md. No new training or GPU render was performed for publication.
- The gallery models have heterogeneous historical recipes; exact all-scene retraining is not established by publishing final PLYs.
- Dataset photographs, corrected masks and supplied clean references are external inputs. DATA_PREPARATION.md records acquisition requirements.
- Optional 18-scene/54-terminal historical snapshot dependencies remain external and distinct.
- GitHub Pages continues to use `gh-pages`; native model downloads do not change its rendering assets.
