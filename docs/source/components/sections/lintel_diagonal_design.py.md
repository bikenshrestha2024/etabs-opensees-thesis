# lintel_diagonal_design.py — Diagonal-reinforcement rule for the lintels

**Python source:** [components/sections/lintel_diagonal_design.py](../../../../components/sections/lintel_diagonal_design.py)
**Current Git blob SHA:** 6d9b0a4fe8fc5a99ac7589a6de3e5f5b6ccdecae
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## NBC 105:2025 Annex A §5.5, printed pages 78–80

[DUDBC, R10](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) governs the following checks.

- Equation 5.5.2(a) uses earthquake-induced shear stress in MPa. Only a strict exceedance of `0.1 √fck Ls/D` requires diagonal steel alone to resist earthquake shear, bending moment and axial compression. `Ls` is clear span and `D` is overall depth. The equivalent threshold in kN assumes a gross area of `tw D`. An unknown stress returns a null decision.
- Equation 5.5.2(b) uses a separate factored shear. For each diagonal, `Asd = 1000 Vu/(1.74 fy sin α)` in mm², with Vu in kN, fy in MPa and α in degrees from horizontal. The area calculation remains available for a proposed diagonal layout even when applicability is unresolved.
- Check each uniform group with `diagonal_detailing`. Use at least four bars of diameter ≥8 mm and special transverse confinement enclosing all bars per §4.3. The §5.5 text limits spacing to 100 mm. Figure 5-1 also labels a perpendicular spacing of 350 mm. This screen applies the stricter text pending clarification. Review both walls for anchorage ≥1.5 times the tension development length. Supply the shorter anchorage and the governing development length for each group.

Missing details remain visible. Spacing and area checks cannot prove special confinement or combined action resistance. `code_accepted` stays false. The optional [hinge](coupling_beam_hinge.py.md) uses a demand-based nominal strength of `2 Asd fy sin α` in N. Its transfer to actual installed reinforcement remains unverified.
