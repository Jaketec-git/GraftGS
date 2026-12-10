# Release status

- Repository: https://github.com/Jaketec-git/GraftGS; source branch: `main`.
- Native release: `inpaint360-native-v1` — 11 scenes, 22 complete FP32 PLYs, 99 camera poses and 66 native reference PNGs.
- Training source base: version 0.3.0, `E1_DGH_Visual-v1`, verified commit `d84c5cdb0cf219882634aece7aadc69251cb7020`.
- Existing scientific implementation and native render adapter remain unchanged. New code covers downloading, checksummed model loading and a rendering command wrapper; documentation and public metadata are updated.
- Publication authorization was confirmed on 2026-12-07; model upload was requested on 2026-12-10. Original authorship and component terms remain in LICENSE and THIRD_PARTY.md.
- Completed raw-input execution: one garden_toys scene, with independent terminal/native reload evidence in VALIDATION.md. No new training or GPU render was performed for publication.
- The gallery models have heterogeneous historical recipes; exact all-scene retraining is not established by publishing final PLYs.
- Reproduction input bundle v1 (2026-12-10): 116 exact corrected garden_toys masks are included in Git, with the fixed configuration, RGB/reference identities and existing evidence. GARDEN_TOYS.md provides English instructions from official input acquisition to completion.
- All 11 scenes have explicit ordered splits, 1,502 RGB identities, 33 historical camera-file identities and historical recipe records. Most historical mask sets and intermediate/teacher dependencies remain external or unpublished; recording them does not make those historical recipes portable.
- Dataset photographs, the supplied reference image and generic pretrained weights remain external downloads. DATA_PREPARATION.md records acquisition and verification requirements.
- Integration checked all 268 incoming manifest entries, all 116 included masks and the 851-file executed scientific source lock. No original RGB dataset archive was downloaded again and no new scientific run was performed. Public reproduction instructions are English.
- Optional 18-scene/54-terminal historical snapshot dependencies remain external and distinct.
- GitHub Pages continues to use `gh-pages`; native model downloads do not change its rendering assets.
