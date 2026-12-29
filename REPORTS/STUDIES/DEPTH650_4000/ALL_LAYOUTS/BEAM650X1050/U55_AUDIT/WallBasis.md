# Uniform 55 mm embedded plate inside a 600 mm wall

## Decision

**Hold for reanalysis.** This study changes the resistance calculation and net concrete thickness on saved P36 actions. It does not predict how a 55 mm plate would redistribute forces. No model, solver input, queue or worker was changed. These values test fit to the project's numerical screening assumptions. Code compliance and section acceptance remain unverified.

## Evidence and findings

The 40 completed P36 intervals cover M0–M6, with 375 cuts per interval and 15,000 unique run and cut pairs. These are short windows. Times in seconds include the record start offset. The 345 MPa plate yield stress is assumed. The 335 MPa alternative tests sensitivity to the plate grade at this thickness. Neither value is a specified rebar yield strength.

| Fixed-action comparison | 345 MPa | 335 MPa | Governing cut |
|---|---:|---:|---|
| Whole pier, multiplied by 1.3 | 0.688464 | 0.709016 | M5 Gorkha XY, Y12_Z4-8_X6-12@4 |
| Plate shear | 0.275432 | 0.283654 | M5 Gorkha XY, Y12_Z4-8_X6-12@4 |
| In-plane interaction, signed samples | 0.943629 | 0.987974 | M6 Loma Prieta XY, X6_Z0-2.5_X6-8@0 at 8.455 s |
| In-plane interaction, independent peak bound | 1.386139 | 1.451548 | M3 Chi-Chi YX, X12_Z0-2.5_X6-8@0 |

Among 12,750 cut-window pairs with signed in-plane samples, none exceeded unity at the recorded sample times. The independent peak bounds exceed unity in 78 and 99 pairs across 29 and 31 windows respectively. These bounds cannot establish concurrent demand. The six shear-only Loma Prieta XY windows M0–M5 lack signed plate axial force and bending moment for 2,250 pairs. Two other windows provide only three plate channels. The sampled stream contains a row at the exact total shear peak for 1,884 of 15,000 pairs. A time match does not restore missing channels.

Of 9,000 pairs with zero link force, 1,461 exceed the net concrete stress reference at sampled times. The largest ratio is 2.023753 at M4 Loma Prieta XY, X12_Z4-6.5_X10-14@4 at 8.375 s. A separate lower bound on the RC shear at peak total force exceeds the reference for 378 pairs. Every window has at least one such pair.

**M5 Gorkha XY** governs the original whole-pier P36 screen at 1.051821. At 47.4575 s the total absolute shear was 32,558.54 kN. The plate absolute envelope was 16,933.27 kN. With zero link force the RC shear magnitude at that instant was at least 15,625.27 kN. Applied to 545 mm of net concrete this gives a reference ratio of at least 1.436124. Signed components remain missing at that instant. The lower whole-pier screen does not resolve the RC demand.

For 6,000 other pairs, subtraction leaves RC plus link. Separate native splits cover 300 of them within the 750 direct M3/M4 Chi-Chi YX rows. Of those 750 rows, 40 exceed the reference at the peak total shear and 65 exceed it on the independent RC envelope. The respective maxima of 1.466873 and 1.483533 occur at M3 Y12_Z48-51.8_X6-12@48. The envelope need not coincide with peak total shear. Do not add direct counts to sampled counts.

## Calculations

The script replays the Study36 wall screens. Use cut length L in mm, forces in kN, moments in kN·m, strengths in MPa and plate thickness t = 55 mm. The gross wall stays at 600 mm and the net RC thickness is 545 mm.

- S = 0.9 fy t L / 1000. Whole-pier ratio = 1.3 max|Vtotal| / (0.6 S). Plate shear ratio = max|Vplate| / (0.6 S).
- R = √(S² − 3V²). Interaction = max(|V| / (0.6 S), (N/R)² + 4000|M| / (L R)). The sample columns use signed plate N, M and V at the same recorded time. Upper columns combine three independent absolute envelopes as a bound only.
- RC shear reference C = 0.8 L × 545 × 0.62√45 / 1000. Where the link envelope is zero, rc_sample = max|Vtotal − Vplate| / C at common sample times. By the triangle inequality, rc_peak_lower = max(0, max|Vtotal| − max|Vplate|) / C bounds the ratio from below at peak total shear.
- Direct.csv checks native total = plate + RC + link at peak total shear and reports separately the RC absolute envelope divided by C. Blank values mean unavailable. Counts marked over refer to ratios above unity for that metric only.

These screens exclude out-of-plane interaction, instability, connector slip, anchorage, boundary transfer and cyclic detailing. Confirm material grade by thickness and rerun the rebuilt geometry under gravity, P–Δ, ESM, MRSM and matched NLTHA with complete simultaneous signed channels before making a sizing decision.

## Files and reproduction

Use Layouts40.csv, Windows40.csv and Sources40.csv for the combined results. The published Cuts40.csv.gz combines the 39-window Cuts.csv with the 40th M4_YX.csv supplement exactly once. Direct.csv supplements existing cuts. The extraction script also produces the 39-window baseline files.

The original Study36/REVIEW_36 tables, Study36/WallStudy/AllStepBounds.json.gz, Study36/ChiChi receipts and Depth650_4000 verified native files must be available under the outputs root. With Python 3.12, NumPy and psutil on Windows, run the following from the repository with a fresh destination. The second command reuses the first output. The script enforces single-thread settings, low priority, source checks and exclusive file creation.

```
python -B docs/validation/20261229_U55/uniform55.py ../outputs ../outputs/U55/Reproduction
python -B docs/validation/20261229_U55/uniform55.py ../outputs ../outputs/U55/Reproduction supplement
```
