# NBC 105:2025 Annex A — RC wall minimums

**Owner:** `components/nbc105/annex_a_rc_detailing.py`.

**Authority:** Annex A printed §§5.1–5.9, pp.76–80, uploaded NBC 105:2025 (R10, SHA-256 `9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e`). Source read directly from the user-uploaded code.

**Pure rule helpers:**
- `rc_wall_detailing_minima`: special RC walls 150 mm or more, **coupled shear walls 300 mm or more**, wall length/thickness >=4, horizontal and vertical reinforcement >=0.0025 of gross area, minimum two curtains where thickness>=200 mm or shear stress>0.25√fck, bar diameter<=tw/10, bar spacing<=min(lw/5,3tw,450 mm).
- `rc_wall_boundary_element_requirement`: gross-section extreme compressive stress **>0.2 fck** requires boundary elements; each end zone length 0.2lw, boundary reinforcement 0.8%–6% (practical upper 4%). Boundary elements may be discontinued where compressive stress <0.15 fck, subject to full engineering review.
- `coupling_beam_diagonal_required`: compares shear stress to the Annex A §5.5.2(a) diagonal-reinforcement threshold **0.1√fck (Ls/D)**.

**Units:** Length/spacing/bar diameter in mm, stress and fck in MPa, reinforcement as a fractional area ratio. Code rejects nonfinite and physically invalid inputs.

**Scope:** These are rule lookup/threshold calculations. Separate evidence is required for member resistance, confinement, diagonal reinforcement details, anchorage, opening reinforcement and structural coupling. A 12 m gross envelope with openings cannot be marked fully code-compliant using these helpers alone.

## Additional checks for the assembled model

- `rc_wall_detailing_screen` accepts partial inputs and reports unknowns separately. A building with coupled shear walls uses the 300 mm minimum. The maximum longitudinal diameter and greater of the two spacings are checked. Missing curtain details cannot be inferred from a smeared FSAM steel ratio.
- `rc_wall_shear_design` implements Eqs. 5.2.1–5.2.4 for factored shear magnitude in kN, strengths in MPa and dimensions in mm. `required_horizontal_mm2` is empty at or above the stress limit, because the section is then too small. `calculated_horizontal_mm2` always gives the value of the equation. It converts a fractional vertical reinforcement ratio to percent for β. An explicit rectangular-section declaration permits 0.8 lw when effective depth is omitted. Required horizontal area is the total across curtains per spacing and includes the 0.0025 tw sv minimum. Above the maximum shear strength the section needs redesign. At exact equality the printed inequalities leave the design branch unresolved. In both cases the function withholds a required area.
- `rc_wall_boundary_element_requirement` uses the gross elastic extreme compression for gravity plus earthquake. For an existing boundary below, a stress equal to 0.15 fck still requires continuation. Missing longitudinal ratio produces an unknown steel result. Only special detailing and a separate short-column capacity check can substantiate a boundary.
- `rc_wall_construction_joint` computes Eq. 5.7 with joint shear stress in MPa, area in mm², signed axial kN positive in compression and fy in MPa. Even when the calculated minimum is zero, the joint still requires crossing steel.
- The [wall model review](../nonlinear_time_history/wall_boundary_mapping.py.md) accepts independent engineer declarations for foundation continuity, §5.4 combined resistance, §5.8 anchorage and §5.9 splicing. No section analysis or drawing acceptance is inferred.

**Tests:** `tests/test_nbc105_wall_model.py`, `tests/test_nbc105_annex_ab_source_checks.py`. No native RC rebar or ETABS file uploaded.

## §5.6 opening reinforcement checklist (source printed p.79)

`rc_wall_opening_rebar_review` compares each side's additional vertical/horizontal reinforcement to at least half the respective interrupted steel area; it checks explicit confirmations that vertical bars extend full storey, horizontal bars receive development length beyond the opening and shear strength is checked at critical horizontal planes through openings. **Boolean declarations are not proof that construction or reinforcement drawing has been verified.** The function makes no combined shell/pier coupling or member-capacity acceptance claim.


## 2026-12-01 addition: column minima
`rc_column_confinement_requirement` checks printed Annex A §4.2.2, §4.2.3 and §4.3 minima for rectangular-link columns (l_o = max(Dc, lcl/6, 450); spacing limit min(Bc/4, 8db, 100); Ash,min = max(0.18 s h (fck/fy)(Ag/Acc - 1), 0.05 s h fck/fy) with h = 300 mm; ρ 0.01-0.04; hoop >= 8 mm; leg spacing <= 300 mm). Equations were read from the page image (printed p. 68). It is a checklist, not a design; Ash provided is the area of the single bar forming a link (printed wording). Tests: `tests/test_nbc105_annex_a_column_confinement.py`.

The same `boundary_steel_screen` serves both the model and evidence checks. Under §5.3(4), printed p. 78, 0.8% and 6% are inclusive limits. Above 4% a separate advisory addresses congestion. For example, 5.87% is within the limits and receives the advisory.

## Materials and coupling beam calculations

- `rc_material_review` uses M20 up through 12 m building height and M25 above 12 m. A grade above Fe 415 needs verified deformed TMT bars with elongation above 14.5%. Actual ultimate strength divided by actual yield or 0.2% proof strength must be at least 1.15. [Annex A §§2.1–2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81)
- `coupling_beam_diagonal_area` calculates Vu/(1.74 fy sin α) for each required diagonal. It reports the minimum area implied by four 8 mm bars, 100 mm maximum special-confinement spacing from the written clause and 1.5 times the supplied tension development length. The angle is measured from the horizontal in degrees and shear is a magnitude in kN. Review Figure 5-1 and project detailing separately. [Annex A §5.5.2 and §5.5(3)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102)

## Explicit link and straight diagonal geometry

- `rc_closed_link` uses the actual long dimension of a rectangular link and verifies its area and spacing. Annex A §4.3(c), Eq. 4.3.3 uses the gross tributary area and the concrete area to the outer link face. Clause 4.3(b) uses the least gross section dimension. If that dimension is unavailable, the function uses the smaller link short side as a conservative spacing limit. Multi-cell layouts also require independent verification of bar engagement and cage clearances. [Annex A §4.3, printed pp. 68–69](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=91)
- `rc_straight_diagonal_ends` uses the clear span and the diagonal end offsets to compute the angle, then projects 1.5 times the tension development length through each support face. Whole-cage cover, clearance and combined action resistance require separate checks. Fe415 and Fe500 use 30 and 36 bar diameters for M40 and higher before the 1.5 factor. [Annex A §4.4.3 and Table 4.3, printed p. 74](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=97) · [§5.5 and Fig. 5-1, pp. 78–80](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102)
