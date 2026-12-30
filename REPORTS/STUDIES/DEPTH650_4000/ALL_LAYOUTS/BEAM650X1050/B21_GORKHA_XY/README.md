# M5 B21 · Gorkha XY

[Excel inputs and link positions](B21_Gorkha_XY_Inputs.xlsx) · [Word summary](B21_Gorkha_XY_Inputs.docx) · [Prior brace screen](../T1_BRACE_SCREEN/README.md) · [Reproduction](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/README.md)

**Input snapshot before nonlinear analysis.** At dispatch the supervisor was waiting for memory for the model-specific 96-mode coupling demand. The live Studio tab shows subsequent progress. The legacy L5R40 hold covers future starts. Its current interval and the separate common Trial 1 queue continue independently.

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
