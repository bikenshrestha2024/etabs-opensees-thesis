# U800 coupling beams, jambs and P36

**Fe550 baseline for research. Hold fabrication and seismic qualification.** The approved scope here is a resistance study. The new action files include the 720 kN level-25 roof load, zero roof live participation in seismic mass and the original fixed openings. No solver inputs were changed by these scripts. The trial reinforcement and steel returns have no verified physical installation, weight or stiffness in the response model.

## Scope and source

The [source register](Sources.csv) records 343 wall-action digests. The ordered M0–M6 model hashes in [Weights](../Build/Weights.csv) were checked against the source files and the 49 combination paths per case. Each model includes 76 source restraint records and uses 32 physical supports in the elastic model, 3,200 P36 panel records and 200 unplated records above the gaps. Use the calculated section cuts for the 100 headers per layout. Full D + L, capacity gravity, seismic participation and factored combinations have different purposes. This assessment uses one ULS gravity file and 24 signed pairs across ESM and MRSM per layout. ESM remains a comparison at this height. Modal sign bounds do not establish simultaneous responses. Native EDB and workbook equivalence, earthquake response and cyclic qualification remain unverified.

All stresses are MPa, lengths mm and force kN unless the column heading indicates otherwise. All reinforcement trials require Fe550 TMT with certified elongation above 14.5% and actual tensile to yield ratio at least 1.15. P36 retains nominal fy = 345 MPa. [NBC 105:2025 Annex A §§2.1–2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81) governs this distinction.

## Coupling beams

[Headers](Headers.csv) use both faces of each 600 × 1,500 mm section at the 2,000 mm gaps. The trial envelopes gravity and earthquake component magnitudes at the same face and paired case. Take the larger of V and 2M/span as V*. Per diagonal use (V*/sin α + |N|/cos α) × 1000 / (1.74 fy). This adds axial equilibrium and an end-moment screen to [NBC Annex A §5.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102). [Stress](Stress.csv) independently takes peak shear. At gross depth 588 of 700 exceed the 0.8944 MPa seismic trigger. All receive two diagonal groups. The peak gross stress is 4.18557 MPa. Eight exceed 0.62√45, a separate wall comparison. Transverse shear and torsion remain outside the in-plane equilibrium check.

| Levels | Each diagonal | Inclination | Group size | Overlapping links |
|---|---|---|---|---|
| 1–10 | 10Ø36 | tan α = 0.5 | 143 × 374 | Ø12 at 48.125 |
| 11–17 | 8Ø36 | tan α = 0.5 | 143 × 297 | Ø12 at 48.125 |
| 18–24 | 6Ø36 | 29° | 136 × 208 | Ø10 at 32 |
| 25 | 10Ø32 | 9.5° | 134 × 344 | Ø10 at 36 |

One diagonal lies on each side of the centre plane. M5 X12_Z13.7_gap14-16, end 0, controls at 3,767.012 kN shear, 3,758.948 kN·m moment and 1,087.978 kN axial magnitude. The required 10,072.82 mm² uses 0.989592 of 10,178.76 mm². [Alternatives](Alternates.csv) show that 8Ø40 at 27.5° meets area but needs 1.101 times the available seat. The 16Ø32 alternative gives only 35.96 mm face cover. Neither is adopted.

[Table 4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=97) stops at Fe500. Provisionally round 36 × 550/500 upward to 40 diameters with unchanged bond. Section 5.5 then gives 60 diameters. This extrapolation needs approval. Each bar starts its own development distance from the inclined bar's face intersection. A square cut normal to the group does not fit. [Details](Details.csv) include half a bar diameter times sin α at each individual tip, leaving only 1.99 mm against an assumed 1,942 mm seat (2,000 − 18 − 40). Check actual bends, end ties, tip stagger, perpendicular bars, cover tolerances and casting. The nominal lower face cover is 40.93 mm. The roof envelope gives 91.37 mm. The minimum nominal diagonal hook gap is 0.45 mm. Adjacent link layers can be only 1.5 mm clear. These geometric reserves are too small to show constructability.

## Confinement and opening steel

[Boundaries](CommonBoundaries.csv) use the largest extreme compression per pier across all layouts before applying the 9 MPa start and 6.75 MPa continuation rule. Static signs stay paired in the axial-moment calculation. Gross 600 mm under [Annex A §5.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=101) and a 564 mm net sensitivity both identify 76 of 200 seats.

[Jambs](Jambs.csv) explore rectangular links separately in the two concrete leaves. The nominal 400 and 800 mm ends would require confinement extended to 610.53 and 954.89 mm to fit three or five cells in each leaf. Each cell has four Ø20 bars. Only bars entirely within 0.2 times the pier length count against the largest Fe550 [end schedule](../Build/PierSizing.csv). The peak area demand ratio is 0.720. With links Ø14 at 86.09 mm the §4.3.3 index is at most 0.974 using the extended gross width and both 227 mm cores. These are alternative area checks. Actual axial and flexural resistance, confinement of the entire concrete section, highly ductile boundary action and continuity through the adjacent web require review.

The leg stations start 47 mm from the opening and repeat every 77/sin α = 172.18 mm. Adjacent hoop cells shift ±8 mm vertically. Each support plane crosses a gap between bar rows. Consecutive diagonal links around two rows share the middle row with a shifted phase. The 4,096 straight crossing samples leave at least 6.34 mm to bars and 1.67 mm to the diagonal links. The 25 mm work-space objective is missed. For each candidate closure plane the two 135° tails are tested at all four corners against bars and rounded diagonal rings. Even the best corner intersects in 2,584 of 4,728 local plane tests. All 76 seats remain open under [§§4.2.3 and 4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=88). Confinement cannot be omitted. An engineered closure and revised cage assembly need separate verification.

[Openings](Openings.csv) estimates interrupted bars under §5.6 by extending the heavier adjacent curtain in each direction across the opening over all layouts. Round the number up, use two curtains and divide the interrupted area equally between opposite edges. Full-height vertical replacements need 2–8Ø36 per edge. The top and bottom need 6Ø36 each per opening with provisional 1,440 mm anchorage beyond the edge. Count both demands where successive openings share a header. Retaining the independent pier schedule plus the estimated vertical replacement exceeds the practical 4% in 12 seats and peaks at 4.901%. The separate extra face layer is short by 10–32 mm at all 200 seats even before a work gap. These are area requirements only. No replacement bars are credited toward the alternative jamb cells or the diagonal groups.

## Plate transfer

[ANSI/AISC 341-22 H6.5–6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) is a supplementary comparison. The steel web and concrete share the same nodes. The cut data contain no measured interface slip or connector action. Model the two paths separately.

* The [web](Piers.csv) forced to carry all shear reaches 0.15251 of 0.90 × 0.6 Fy × 36 × width, contingent on stiffening. The [elastic buckling comparison](Buckling.csv) uses simply supported edges with kτ = 5.34 + 4(short/long)². The bare-plate index reaches 1.837 in 75 Y panels. The ideal transformed bound uses 0.5 Ec and both concrete leaves. Neither bound demonstrates composite buckling with incomplete bracing.
* The [two-face masks](Masks.csv) use Ø19 × 160 mm headed studs on a 76 mm candidate grid. Read each binary row at increasing z and each bit at increasing x. Reserve each inclined stack plus 16 mm head radius and 25 mm allowance. The provisional 423,908 shanks per building exclude the nominal end zones. Interior x intervals or free end bands exceed a 608 mm comparison in 150 panels. Extended jamb zones, openings, welded returns and receiver hardware further restrict the arrays. Verify actual spacing, edge distance, concrete breakout, pryout, weld access, stud mass and casting.
* Under [AISC 341 D2.8](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=88) and [AISC 360 I8.3](https://www.aisc.org/2022spec), assumed 450 MPa stud ultimate strength gives a shank-only shear ceiling 62.199 kN. The interaction reserve in [Exchange](Exchange.csv) uses the 5/3 powers and a 71.77 kN tension ceiling. Actual tension due to plate buckling is unresolved. Forcing each whole pier shear through the studs peaks at 0.42640. This is a sensitivity calculation.
* [H6.6d](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181) uses the lesser expected shear strength for collective transfer. The concrete value is unverified. [Transfer](Transfer.csv) uses the full expected steel probe of 0.6 × 1.10 × 345 × 36 N/mm. The collective index peaks at 0.546 and the highest local elastic demand at 3.499. A transfer equal to 4.154 MPa over the net concrete area would just reach the worst local elastic limit. No measured concrete capacity is available.
* The two shear strips have relative rigidity GsAs GcAc/(GsAs + GcAc). Exchange loads steel at one end and concrete at the other. Through transfer loads steel at both ends with a parallel RC path at assumed 0, 3 or 6 MPa. Use 0.5 and 0.7 of Ec and shank stiffnesses 25, 100 and 400 kN/mm. With a monotonic ideal-plastic limit [5,400 solutions](Slip.csv) require up to 2.480 mm at a stud and up to 1.008 mm beyond the first cap in a different case. Row force residuals stay below 10⁻⁶ kN. These displacements require qualification.
* [Trimmers](Trimmers.csv) tests continuous CJP around the four edges as a separate alternative. The 36 mm throat and trial 550 MPa filler give 8.91 kN/mm against 7.452 nominal web demand. Return actions include the full expected steel and the assumed active RC. A favourable equal split sends half each 3.8 m storey or panel width into each end. Axial yielding, CJP shear and receiver gross shear checks reach 0.9713 with trial vertical thicknesses 380, 170, 110 mm and horizontal thicknesses 75, 140, 210 mm for 2, 4, 6 m piers respectively. These oversized returns displace concrete and interfere with the diagonal groups. The integral 36 mm return is insufficient. Neither alternative establishes a built load path. Joint interaction, high-ductility boundary design, member stability, splices, fatigue and cyclic testing remain open.

## Replay

From the repository root set the project interpreter and run the following with assertions enabled. Preserve approved inputs and use the model and Build subfolders of the matching study.

~~~powershell
$py = 'D:/condaenvs/etabs_env312/python.exe'
$plate = '../outputs/Roof800/Plate'
foreach ($script in 'wall','path','slip','jamb','openings','check','verify') {
    & $py -B "$plate/$script.py"
    if ($LASTEXITCODE -ne 0) { throw "Review $script before continuing" }
}
~~~

The checks cover stored actions and calculation consistency. Original reference implementations are preserved under docs/validation/20261227_UNIFORM800. No construction release, repository changes, seismic-history runs or native reconciliation are included in this work.
