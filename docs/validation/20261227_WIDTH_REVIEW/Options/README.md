# M0, M1, M3 and M5 common U800 frame

**Hold.** With a 1.05 mesh allowance and the uncapped 2.75 adjacent-member check, selecting reinforcement anew still leaves four beam zones and six columns over the retained limits. The larger brace reaction applied to both supports gives 12 flagged zones in total. All six columns govern in the M5 Y stability combination at storey 12. None of the twelve comparisons releases P36 anchorage at 250 wall ends.

## Why moving the column bars cannot resolve the uncapped check

[NBC 105:2025, Seismic Design of Buildings in Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) Annex A §4.2.2(c), printed p. 65, sets the longitudinal upper ratio at 0.04. At 1,300 mm square the corresponding limit is 67,600 mm². At 0.87 × 550 MPa, the project design stress for steel, the upper pure tension is 32,346.6 kN. No tension strength is credited to concrete.

For symmetric reinforcement, all bars at their tensile design stress give zero bending moment about the centre. Relieving bar tension or adding compression can only increase the axial force towards compression. Each such increment has a lever arm of at most 0.650 m. Thus a column resisting tension T has a generous upper bound on either moment of (32,346.6 − T) × 0.650 kNm. Column 50 requires 5,614.22 kNm against at most 5,490.10 kNm. Columns 50, 70, 210 and 230 exceed even this single-axis bound. All six exceed the resulting biaxial bound under the project's linear sum for tension. That last comparison is specific to the interaction rule in rc_section_design.column_use. A 4.4% cage would exceed the cited NBC limit.

## What the comparisons hold fixed

The 800 × 1,000 mm beams and 1,300 mm square columns use M45 and Fe550. The four archived assemblies have separate pinned force sets and 196 input folders. The design combines 164 force groups, including the 16 frame-only 25% groups per layout. Each option reselects the common bars and rechecks 1,786 zones over 750 spans, 450 columns and 900 joint directions with 36 roof strong-column waivers. Each includes 1.4 capacity shear based on the new end resistances, a 415 MPa cap for shear reinforcement, the 4 MPa shear stress screen and 0.30 residual brace share. All demands are frozen. No new global, connection or history analysis was made.

- **105** retains 1.05 on beam bending and shear. **native** uses the section script's default 1.005 and 1.02. **100** removes both allowances solely to quantify their effect. None of these settings is a mesh convergence study.
- **275** uses 1.1 × 1.25 × 2.0 on the earthquake part of adjacent axial force and bending. This is the steel braced-frame comparison from NBC 105:2025 Annex B §§1 and 6.2, Eqs. 6.2.1–2, printed pp. 81 and 94. Applicability to this hybrid frame needs review. **yield** uses the project's level-dependent brace-yield cap, resulting in 2.27658 or 2.75. **plain** omits that additional amplification. The cap and omission are analytical sensitivities. The separate unbalanced brace force remains active in both.
- **source** keeps the original path with eight projected wall gaps below 25 mm. **offset** uses 65 mm between crossing directions on floor 12, giving 25 mm or greater projected bar gaps. **compact** also shifts both directions 4 mm outwards at the four wall corners on each of floors 13 and 25. The outer face assumes 25 mm cover and 12 mm links. Actual cover, fire, bar transitions, anchors and through-wall transfer still need verification.
- Only **Mesh100_yield_compact** clears both beam reaction screens and the column and joint screens together. This requires relaxing both engineering assumptions. It is a sensitivity only. **Mesh105_yield_compact** still reaches 4.184 MPa with the larger reaction, despite passing the support-specific check. The search is finite. A beam flag concerns the selected schedule, whereas the independent symmetric-column bound applies across cage layouts.

## Evidence and reproduction

Factors.csv lists all variants. BeamExceptions.csv distinguishes support-specific failures from larger-reaction sensitivities. ColumnBounds.csv gives simultaneous signed-case demand magnitudes and the symmetric-cage bounds. Sources.csv identifies the inputs.

Regeneration requires this directory under outputs/WidthReview, the sibling directions.py, the archived outputs/Level800 study including its Frame code, and the repository's Python environment. From the repository root run the following PowerShell commands with assertions enabled.

```powershell
$folder = '../outputs/WidthReview/Options'
$variants = Import-Csv "$folder/Factors.csv"
foreach ($variant in $variants) {
    $mesh, $adjacency, $route = $variant.variant.Substring(4).Split('_')
    python -B "$folder/compare.py" $mesh $adjacency $route
    if ($LASTEXITCODE -ne 0) { throw $variant.variant }
}
python -B "$folder/summarize.py"
```

The local Mesh subdirectories contain the per-option designs and intermediate data. The compact CSV package reports the comparisons without duplicating those intermediate files.
