# NET60 exterior beams after staggering and splitting bars

[Hook geometry and baseline assumptions](CHS457_HOOKS.md) · [Calculation](../source/components/nbc105/chs457_split.py.md) · [Beam ends](../../REPORTS/STUDIES/CHS457/Recheck/Split_Ends.csv) · [All layouts](../../REPORTS/STUDIES/CHS457/Recheck/Split_Summary.csv)

**Reject the proposed split arrangement as a common detail.** Moving bars inward causes 164 distinct beam ends to exceed unity in at least one strength screen. The wall alternative keeps 480 × 1000 mm M45 beams and Fe500 steel. No additional stiffness or mass for beam stubs is included in the saved actions.

| Action | Original peak | Split peak | Distinct ends over 1 | Layout and end combinations over 1 |
|---|---:|---:|---:|---:|
| D + L | 0.337 | 0.337 | 0 | 0 |
| Factored gravity | 0.433 | 0.433 | 0 | 0 |
| ESM ULS | 0.999 | 1.089 | 112 | 212 |
| MRSM ULS | 0.896 | 0.955 | 0 | 0 |
| ESM SLS | 0.998 | 1.124 | 68 | 220 |
| MRSM SLS | 0.951 | 1.060 | 20 | 44 |

Individual beam ends recur across actions and layouts. ESM ULS is a comparison. SLS actions are compared to strength only. Separate deflection, vibration and crack checks remain necessary. The separate Annex B, IS shear and initial stability cases are excluded.

The worst result was M1, level 7, beam 908 START, bottom face, ESM SLS X positive with positive eccentricity. The centroid moved 108.22 mm inward. The original and relocated ratios for that same action were 0.99258 and 1.12411. The moment was −817.41 kN m on the hogging-positive convention, with 27.21 kN m torsion contributing 49.35 kN m equivalent bending. Six overstressed ends occur at roof level. Of the 164 flagged ends, 44 have a row change without an additional orthogonal offset. Merely swapping the two axes will not resolve all the failures.

## Scope and zero axial actions

The calculation uses 550 ends, seven layouts and 38 captured actions in each layout. The replay checks all station and sign alternatives from the existing frame-action reader. The larger of the top and bottom ratios is retained. Axial force, signed moment and torsion stay concurrent within each resolved combination or spectrum bound. A spectrum bound is not a time sample. A direct audit found zero local axial force in all 2,188,032 alternatives for these ends. Consequently the interaction curves are evaluated at zero axial force. Verify diaphragm constraints, collector transfer and local force recovery before relying on this model for actual axial demand.

The shifted curves use the existing strain-compatible [section model](../source/components/nbc105/rc_section_design.py.md), IS 456:2000 §§38.1, 39.1 and 41.4.2, and the same side steel. The nominal torque contribution is |T|(1 + D/b)/1.7. The two opposite-face demands are the nonnegative parts of this contribution plus or minus the signed bending moment. The exact number of bars on each layer sets its area. The cross-direction offset applies from the outer row inward. Rows within each face retain the previous minimum pitch. Each original peak is bounded by the previously published frame screen including shear. Changed effective depth, attachment details and moment capacity also affect capacity shear, joint transfer and reinforcement limits. They require a separate redesign.

## Can the same centroid be retained?

No complete route was identified under the current cover and straight-through entry assumptions. There are 200 paired corners. At 196 of them at least one face has a single outer row in both directions, including 156 top and 168 bottom intersections. The bars cross at the same face depth allowance. Moving either set inward shifts its centroid, since no other bar on that face can move outward through the specified cover. Sharing a plane for opposed hook tips inside a stub does not cure a crossing within the column core. At the 150 single-exterior-direction joints only 36 of the existing schedules provide at least 5 mm to the assumed vertical bars, even before coordinating the transverse through beam.

Keep the original strength calculations separate from the geometric trial. A new candidate must jointly select areas and actual row elevations, then repeat the connection and capacity checks. See [NBC 105:2025](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=95), Annex A §§4.1 and 4.4, in particular §4.4.2, pp. 72–73, Figs. 4-11 and 4-12.
