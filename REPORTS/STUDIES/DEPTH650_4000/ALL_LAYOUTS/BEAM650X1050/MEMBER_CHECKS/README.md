# Member checks, axial restraint and damper participation

[Excel workbook](Depth650_Member_Checks_Axial_FVD_2026-12-28.xlsx) · [Word report](Depth650_Member_Checks_Axial_FVD_2026-12-28.docx) · [Filtered checks](MemberChecks.csv) · [Window identities and verified downloads](Windows.csv)

**Use the current P36 model only as the reference while Taper17 is being checked.** The snapshot includes all 14 Loma Prieta ULS windows and both Gorkha orientations for M0. These are short intervals. A solved interval does not establish design acceptance.

## Find a member

In Studio choose a completed run under **Progress and peaks**, then **Check selected run**. Tab 12 also opens directly. Select **All windows** to compare layouts. Use the Basis filter to separate screens, comparisons and missing evidence. Every row reports one governing location or one M6 receiving-beam segment. Times refer to the original earthquake. Blank times have no verified peak timestamp. Select a row to read the basis and limitations.

| Evidence | Rows | Interpretation |
|---|---:|---|
| Project screens within limit | 304 | Closest at M5 Loma Prieta XY, floor 2, pier Y12_Z4-8_X6-12, 0.91613 at 7.6625 s |
| Above reference | 132 | Includes nine M6 beam segments reaching first bar yield. Check strain, rotation and load transfer. |
| Within reference | 84 | Applies to the listed comparison only |
| Missing interaction | 6 | Repeat M0–M5 Loma Prieta XY after the campaign. Only shear was saved. |
| Member absent | 16 | No corresponding device or brace |

M0 Loma Prieta YX and M0 Gorkha YX have three plate components. Retain their repeat remarks. The M6 first-storey P36 interaction reached 1.90237 XY and 1.66724 YX. The in-plane comparison needs force recovery and composite transfer verification.

## M6 receiving beams and devices

[Segment replays](M6_Loma_Prieta_Axial_replay.csv) and [summaries](M6_Loma_Prieta_Axial_summary.csv) compare 0.00001 and 1.0 using the same local rotations. Median peak shear ratios were 1.855 XY and 1.925 YX. Only the global replay can measure redistribution and a change in FVD work. [Rigid-diaphragm limitations](https://opensees.berkeley.edu/wiki/index.php/Rigid_Diaphragm_Consequences)

[Devices](FVD_legs.csv), [floors and axes](FVD_levels.csv), [work and input](FVD_windows.csv) and [response changes](Loma_FVD_changes.csv) cover 160 histories. M6 viscous work was 6.27% and 7.74% of signed input in XY and YX. Force peaked at storey 25 and travel at storey 13. The M5–M6 comparison also changes the brace stiffness. [Maxwell damper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html)

## Separate Taper17 candidate

**M0 update.** With 96 modes, ULS mass reached 95.29614% in X and 93.13264% in Y. Y first crossed 90% at mode 61. The [six M0 serviceability cases](Taper17_M0_MRSM.csv) reached peak drifts of 0.10748% and 0.13454%. The ULS spectrum remains pending in this snapshot. A completed mass check alone does not qualify the candidate.

[M0 ESM and P–Δ](Taper17_M0_ESM.csv) · [M0 modal mass](Taper17_M0_modal.csv) · [Reproduction files](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261228_MEMBER18)

The 55/55/45/45 mm plate schedule with 36 above, revised Fe550 reinforcement and CHS 406.4 × 20 remains separate. At 40 and 48 modes the gravity-loaded M0 ULS Y mass was 89.999159%. The first-order MRSM combination basis gave 90.000728%. Use full precision. ULS ESM here is for comparison. See [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) §§3.2, 5.1 and 7.3.
