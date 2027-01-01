# Seven original Trial 3 critical XY intervals

[Excel comparisons](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_63/Trial3_Review63.xlsx) · [Word report and figures](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_63/Trial3_Review63.docx) · [Detailed tables and reviewed reports](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_63) · [Five-window baseline](../20261231_REVIEW62/README.md)

**All 170 checks on the current project list passed in these seven short intervals. Overall member acceptance remains open.** This review completes the M1 and M3 Gorkha XY windows at 41.785–49.285 s. Each had 21 original screens within limit, with seven of 13 reference ratios over one. The common project list at c11c31590 uses 24 checks each, including expected hoop strength, directional column interaction and reconstructed joint shear. Project63.csv preserves all seven original jobs under that list. The two sets of checks overlap. Do not add their counts. Independent interaction, restraint and cover comparisons follow.

The seven windows comprise Gorkha M1, M3, M5 and M6, Loma Prieta M0 and M4, and Kocaeli M2. The [wider programme](../20261231_FINAL_RUNS/README.md) includes other records and later reinforcement. These seven use the original four-leg S13 cage. There is no matching six-leg rerun of this set. Changing the reinforcement alters the response, so fixed-action estimates cannot replace a matched history. The maximum project ratio here is 0.87665 for M2 damper force. M1 and M3 have no dampers. No new building analysis was run for this review.

## Gorkha results

| Quantity | M1 | M3 |
| --- | ---: | ---: |
| States including initial gravity | 3,124 | 3,122 |
| Bisections at unchanged tolerance | 123 | 121 |
| Maximum project ratio | 0.77100 | 0.75871 |
| Beam 287 shear with torsion, original design | 0.98133 | 0.94669 |
| Beam 287 cover strain divided by 0.006 | 1.03962 | 0.89584 |
| Concurrent core strain divided by assigned limit | 0.47215 | 0.40548 |
| Conditional beam strain upper bound under reduced restraint | 1.02959 | 0.88421 |
| Column 193 design interaction | 1.45434 | 1.30936 |
| Confined linear sum | 1.00586 | 0.91215 |
| Confined directional surface | 0.73491 | 0.66903 |
| Axial force above the 0.40 fck Ag reference, columns | 31 | 40 |
| Reconstructed joint shear, rounded project maximum | 0.35817 | 0.37071 |
| Conditional joint link demand with side bars, Fe550 | 0.92341 | 0.94042 |
| Plate interaction at 0.9 Fy over all states | 1.22361 | 1.31367 |
| Plate interaction at 1.1 Fy over all states | 0.86920 | 0.93629 |
| Coupling shear divided by nominal yield | 1.000008 | 1.000014 |
| Sampled coupling interaction on reduced design basis | 1.34548 | 1.34316 |
| Coupling hinge rotation divided by plateau | 0.08275 | 0.14799 |
| Braces reaching nominal compression or tension, unique | 15 of 20 | 12 of 56 |

**Beam 287.** At S13, segment 1, end I, M1 crossed the plain concrete marker in 17 of 376 samples. The first crossing was at 47.045 s and the peak at 47.105 s. The shear and torsion maximum was earlier at 47.085 s. Cover63.csv uses concurrent core strain at the cover maximum. A cover crossing does not establish core crushing. Under the 0.75 strength factor sensitivity, the four-leg expected comparison reaches 1.02800. Changing only the 28 S13 receivers at saved forces gives a local M1 peak of 0.84264. Unchanged S22 beam 471 then governs the 750-beam comparison at 0.93376 for M1 and 0.91202 for M3. The conditional strain bound above unity is inconclusive. Actual crosstie support still needs verification.

**Columns.** Uniform M45 refers to cube strength. The installed 36 MPa plain strength follows the model's 0.80 multiplier. Confined properties apply only in the assigned cores and wall ends. Cover and webs stay unconfined. The linear check uses the sum of absolute moments divided by the axial-dependent uniaxial confined capacity. The other check uses resultant bending and the directional section surface. Reconcile63.csv attributes both to the published [column strengths](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES/Column_Strength.csv). The underlying directional grid was not independently reproduced. Only the design comparison places the governing sample at 47.145 s, S25 column 193 end J. The axial envelope divided by 0.80 P₀ instead governs at M1 S6 column 95 and M3 S2 column 1009. The grade-based 0.40 fck Ag reference governs at S1 columns 60 and 1010 respectively. Even 1,400 mm and M50 would leave seven M3 columns above that separate reference at saved forces. No grade or cage was changed.

**Joints.** Matched63.csv traces the project ratios to sampled signed beam and column equilibrium. Denominators reconstructed from the lower column cage are conditional. At the governing M1 S13 X joint above column 149, changing from eight to six effective legs gives approximately 0.39525 at the same location. The independent bar-force comparison follows [NBC 105:2025 Annex A §§4.3–4.4](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=92). It compares required supplemental reinforcement with assumed available links. The Fe550 side-bar bound is below one over 864 nonroof directions per layout. Crediting only 415 MPa puts four X directions above one in each. Each layout still lacks 36 roof reversal bounds and direct panel histories. Neither calculation verifies actual tie placement.

**Wall and coupling.** Each of 375 cuts per layout balances signed RC, plate and link actions across every saved state. The largest absolute shear residual was below 2 × 10⁻¹¹ kN. Plate and wall peaks need not coincide. Four M1 and five M3 cuts exceeded the 0.9 Fy interaction reference. The 1.1 Fy sensitivity clears both new windows, but the original M2 sample still reaches 1.07220. The full-bond model cannot demonstrate physical restraint against plate buckling. See [ANSI/AISC 341-22 §H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180). The separate reduced effective length RC stress comparison reaches 1.67574 and 1.70484. Nominal coupling yield can occur with small rotations. The force interaction at 376 concurrent samples exceeds the reduced design reference on 81 and 74 beams. No interaction is calculated by adding independent maxima.

## Audit and access

The stale controller count followed a Windows file replacement denial. Both final records verified after exit at 7.5 s, tolerance 10⁻⁷ m and no relaxed steps. The two missing reports were recovered offline once from the frozen input and recorded histories. Native reports remain unchanged. Use the reviewed Word copies for numeric brace counts. The two archive receipts bind separate output-only packages to their verified remote bytes and GitHub links. M1Exchange63.csv and M3Exchange63.csv identify both Studio files and the linked Revit IFC geometry. These links do not carry the nonlinear analysis definition.

In the main NLTHA window open **Earlier trials → Review 63**. The 39 rows show all seven cases, with an amber filter for elevated comparisons. Review 62 retains its original cutoff. Both Studio catalogues expose the shared report pair plus case reports with matching job, model and identity. Reopen a viewer when convenient to load updated code. No monitor, worker, hold or queue was changed.

From the repository root run `python -B docs/validation/20261231_REVIEW63/verify63.py --objects .` to verify the report index, coverage, manifests and original T3 objects. In a copy without Git, omit the flag or point it at a checkout with the original objects. The older Review 62 verifier is frozen and does not recognize later GUI and schedule hashes. The new verifier checks their identified successors and independently requires the original 65 manifest entries. The model-specific extraction scripts are historical provenance. Do not use them to rerun completed work. The aggregate check data, Office reports and plots contain no raw ground motion.
