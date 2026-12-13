# lintel_diagonal_design.py — Diagonal-reinforcement rule for the lintels

**Python source:** [components/sections/lintel_diagonal_design.py](../../../../components/sections/lintel_diagonal_design.py)
**Current Git blob SHA:** 1b49e9a8d0e3a03dbc3e319d71aabb739c374b01
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## NBC 105:2025 Annex A §5.5, printed pages 78–80

[DUDBC, R10](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) governs the following checks.

- Equation 5.5.2(a) uses earthquake-induced shear stress in MPa. Only a strict exceedance of `0.1 √fck Ls/D` requires diagonal steel alone to resist earthquake shear, bending moment and axial compression. `Ls` is clear span and `D` is overall depth. The equivalent threshold in kN assumes a gross area of `tw D`. An unknown stress returns a null decision.
- Equation 5.5.2(b) uses a separate factored shear. For each diagonal, `Asd = 1000 Vu/(1.74 fy sin α)` in mm², with Vu in kN, fy in MPa and α in degrees from horizontal. The area calculation remains available for a proposed diagonal layout even when applicability is unresolved.
- Check each uniform group with `diagonal_detailing`. Use at least four bars of diameter ≥8 mm and special transverse confinement enclosing all bars per §4.3. The §5.5 text limits spacing to 100 mm. Figure 5-1 also labels a perpendicular spacing of 350 mm. The project adopts 100 mm per §5.5 and the 2026-12-13 design instruction. A stricter applicable §4.3 limit still governs. Review both walls for anchorage ≥1.5 times the tension development length. Supply the shorter anchorage and the governing development length for each group.

Missing details remain visible. Spacing and area checks cannot prove special confinement or combined action resistance. `code_accepted` stays false. The optional [hinge](coupling_beam_hinge.py.md) uses a demand-based nominal strength of `2 Asd fy sin α` in N. Its transfer to actual installed reinforcement remains unverified.

For the supplied diagonal groups, invert Eq. 5.5.2(b) with their common grade and angle. Use the smaller of the two areas. The steel-only resistance in kN equals 1.74 times that area in mm² times fy in MPa times sin α divided by 1,000. Keep this separate from nominal hinge strength inferred from the demand. If either group lacks a bar schedule, the resistance stays unknown.
