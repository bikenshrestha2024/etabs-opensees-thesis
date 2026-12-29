# Depth650 · M5 embedded plate comparison

**Use the 55 mm plate on storeys 1–5 and 36 mm above as the first numerical trial.** The frame, coupling beams and 600 mm gross wall are common to the three M5 cases. At fixed forces this is the shortest continuous lower band that brings the sampled combined plate reference below one on every storey with data. A band ending at storey 2 leaves a reference of 1.399 on storey 3. Full-height 55 mm costs 51.4216 m³ more steel and changes the first period by just 0.00467 s relative to the lower band. Dynamic shear can redistribute, especially at the change of thickness.

## Results from the revised M5 building

| Plate by storey | Steel m³ | Added dead load kN | T1 s | 96-mode mass X / Y, % | Max pier screen¹ | Max N–M–V reference¹ |
|---|---:|---:|---:|---:|---:|---:|
| C36R40 · 36 throughout | 121.9104 | 0 | 2.27342 | 94.73 / 93.78 | 1.05182 | 1.90237 |
| L5R40 · 55 on 1–5, 36 on 6–25 | 134.8304 | 672.05 | 2.22575 | 94.24 / 93.35 | 0.77211 | 0.94363 |
| U55R39 · 55 throughout | 186.2520 | 3346.79 | 2.22108 | 94.31 / 93.67 | 0.68846 | 0.94363 |

¹ The two right columns reapply archived P36 **M0–M6** forces. Mass, weight and periods come from the revised **M5** models. All 18 gravity balances passed at 32 supports. The 96-mode mass check uses [NBC 105:2025 §7](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf). Modal coverage alone cannot determine member performance.

## Why the shear checks disagree

The P36 M5 Gorkha XY peak at 47.4575 s was 32,558.54 kN on storey 2 at Y12_Z4-8_X6-12@4. Applying 1.3 to the whole pier and comparing with the plate shear reference gives **1.051821** at 36 mm. Using the plate's own shear envelope gives **0.420799**. At unchanged total force, 55 mm gives **0.688464** for this pier. The L5 maximum then moves to storey 13. The N–M–V column compares simultaneous sampled axial, bending and shear actions against an assumed yield reference. Six Loma Prieta XY intervals lack those actions. They remain blank. None of these three quantities measures the concrete portion at the dynamic peak.

For this numerical study the wall has coincident [RC wall](https://kkolozvari.github.io/E-SFI-MVLEM-3D/) and [steel shell](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html) nodes. The embedded plate displaces concrete, giving 272.5 mm per face at 55 mm and 282 mm at 36 mm. Full compatibility is an assumption. Isolated cyclic panel checks at equal total shear place 50.46–56.72% in the 55 mm plate on first loading. The concrete reference still exceeds one. Use simultaneous, signed component cuts for a new building history and check equilibrium before inferring dynamic load sharing.

The 100 coupling beams remain 600 × 1,500 mm with a 2,000 mm clear span and no plate. M5 has 112 CHS 406.4 × 20 mm braces and no FVD. Retain Cd 5,200 and α 0.4 at both M6 device levels. No change has been applied to the old P36 models.

## Local Studio

Open **Plate comparison.cmd** or tab **16 Plate comparison** in either project Studio. The top table reads local solver progress. The lower filters show historical actions by layout, motion and axis. Coverage counts the intervals with simultaneous N, M and V. A gold reference above one calls for review. Red marks a shear screen exceedance.

**Run isolated ESM + MRSM** uses the dedicated CQC coupling inputs, then five ULS stages per pending model. One local worker runs at low priority, checks memory, commit and disk, and requires both old dispatch pauses. **Pause after model** holds the next job. Closing the window leaves the worker active. The batch never launches a nonlinear history. Independent completed cases are skipped and incomplete attempts need inspection.

The [workbook](Depth650_Review_40.xlsx) and [report](Depth650_Review_40.docx) capture gravity, modal and historical results at issue. The GUI displays subsequent solver results separately. The proposed band remains a numerical comparison pending matched response.
