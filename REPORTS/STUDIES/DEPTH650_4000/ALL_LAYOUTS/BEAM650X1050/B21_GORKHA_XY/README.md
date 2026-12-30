# M5 B21 · Gorkha XY

[Excel inputs and link positions](B21_Gorkha_XY_Inputs.xlsx) · [Word summary](B21_Gorkha_XY_Inputs.docx) · [Prior brace screen](../T1_BRACE_SCREEN/README.md) · [Reproduction](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/README.md)

**M5 Gorkha XY evidence.** The workbook and Word note describe the assignments before launch. The [B21 launch receipt](B21_Launch.json) records the first observed nonlinear progress after the 96-mode coupling demand. The live Studio tab shows subsequent progress. L5R40 remains held for future starts. The ongoing L5R40 interval and the common Trial 1 queue continue independently.

### B21 modal and coupling results

The first period was 2.20034 s. The 96 modes captured 94.19% of the X mass and 93.34% of the Y mass. The [100 coupling beams](B21_Coupling_CQC.csv) reached a maximum elastic CQC demand of 2,786.01 kN on member 844 at storey 4. Its matching design strength was 4,437.50 kN, giving a ratio of 0.62783. The nonlinear response of B21 remains pending in this snapshot.

### Completed original Trial 1 interval

[33 governing checks](T1_original_Gorkha_XY.csv) · [25,659 location and check pairs, compressed CSV](T1_original_locations.csv.gz)

The original Trial 1 record covers 7.500 s, 3,133 accepted states and 375 verified cuts. All 18 numerical screens were within unity. The largest ratio was 0.75453 on beam 678 at storey 7 for simultaneous shear and torsion. Of 15 separate references, 10 exceeded unity. The brace design compression reference reached 1.19693, plate interaction reached 1.36403 and net concrete shear stress reached 1.50291. The beam bar yield reference relies on the original recorder locations. These flags need separate interpretation. They do not provide B21 results or establish acceptance.

### Assignments

| Assignment | Common Trial 1 M5 | B21 M5 |
|---|---|---|
| Braces on storeys 13 and 25 | 112 CHS 406.4 × 20 mm | 112 CHS 406.4 × 21 mm |
| Receiver beams on those storeys | 28 per level, 950 × 1,150 mm | Same |
| Links on 26 affected storey 25 beams | 100 mm pitch | 75 mm pitch in 74 zones only |
| Columns | 450 at 1,300 × 1,300 mm | Same |
| Wall and embedded plate | 600 mm gross, 55 mm plate on 1–5 and 36 mm on 6–25 | Same |
| Coupling beams | 100 at 600 × 1,500 mm, 2,000 mm clear span | Same |
| FVD | None | None |

The added brace weight is 47.913 kN. The original Trial 1 run uses a different bar schedule. L5R40 uses larger beams. The common Trial 1 control is needed to isolate the combined B21 change. The earlier 30% and 0% residual compression sensitivities are conditional checks. The zero-residual case still flagged all 56 receivers even with closer links throughout.

The case covers Gorkha XY ULS from 41.785 to 49.285 s with a target step of 0.0025 s, 2.5% damping and tolerance of 10⁻⁷ m. The private runner checks the input identity, full member history and simultaneous wall force components at 375 cuts. Its local reports follow completion. A completed window alone cannot establish a whole-building pass.

| Artifact | SHA-256 |
|---|---|
| Model | `5d52dca209503f73f5ff8f20e510065f00cc3ffe87cb03da9346dbb63222b8b9` |
| Configuration | `bf711390a3fab04f43e93810acf04ef829ed36c5ca5b1068377a474e4a0cadbf` |
| Table digest | `ed82f5b1d3daaa2df5a14a8b35141e2ae0b21262de6c74ae5bb18cca0b4b605f` |
| Mechanical frame | `4b1b49dcb266c4155d420e26791e736ace0d9fc3bc2424d3eb349a04b06845e1` |
