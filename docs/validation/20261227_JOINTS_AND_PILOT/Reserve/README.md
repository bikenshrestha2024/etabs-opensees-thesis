# Beam reserve and the brace force at midspan

**Hold for reanalysis.** All numbers refer to the M45 Common550_CHS406x20_P36 saved actions from 20261226_235303. No section, bar, active project or earthquake run has been changed by this screen.

## What the bars can solve

The common 550 × 1,000 mm beams can absorb a 5% increase in design bending moment and the beam shear used to select hoops under the existing capped brace model. The 1.05 factors are sensitivity assumptions. The selector adds the concurrent torsion term separately. It recalculates the hinge-capacity shear after selecting longitudinal bars and checks both possible tension faces. In **Beams_reserve.csv**, the maximum bending ratio at the original demands falls from 0.994978 to 0.953734. Under the 5% allowance the bending ratio is 0.999970 and the hoop check reaches 0.998853. The longitudinal bars change in 1,278 zones and hoops change in 284, with 1,404 distinct changes in 1,786 zones. The minimum nonroof strong-column ratio is 1.874 against 1.2. The 450 column cages remain unchanged.

This solves only the ordinary beam reserve check. The inverted-V apex pull still reaches 0.998764 and the extra moment allowance does not scale the plastic mechanism for this pull. Increasing the pull by 5% through the residual-share sensitivity from 0.54 to 0.517 leads to 28 failed shear zones even with fresh bar selection. The 0.30 residual screen produces 168 failed shear zones using 1.05M and 1.02V, peak equivalent stress 5.638 MPa versus 4.0 MPa. Tighter hoops cannot eliminate a concrete stress exceedance.

## What changes beside braces

Claude’s review counts individual members by layout. This study counts common beam zones and column segments across all layouts. M0 and M2 have no steel-brace amplification of their own. The 142 beam-zone and 36 column flags at 2.75 are a recheck of the nominal schedule. Redesigning longitudinal steel for the full 2.75 and applying 1.05M and 1.05V (strict) clears flexure on the beams, but it raises capacity shear above the limit at 60 beam zones and leaves 10 storey-12 columns beyond the section interaction curve. The worst column is 230 at 2.087. See **Flags.csv**. Its case field identifies the flexural combination, which may differ from the source of the worst shear.

## What to test next

**B850C1450_1550** is a prototype, common to every layout. Widen 116 beams from the union of parallel brace-adjacent lines in all seven layouts to 850 mm, preserving the 1,000 mm depth. Levels 12, 13, 24 and 25 contain 30, 28, 30 and 28 such beams. Keep all other beams at 550 mm. Increase square column sections from 1,100 to 1,450 mm and from 1,250 to 1,550 mm. Keep the openings and the nominal brace and wall sections. The candidate schedule has zero flags in the recomputed member strength, strong-column and joint-steel checks at 2.75, residual 0.30 and 1.05M and 1.05V. The maximum equivalent shear stress is 3.771 MPa. The apex mechanism still reaches 0.997539. Trial 800 mm widths with 1,400 and 1,500 mm columns leave four shear zones above the limit.

**U850C1450_1550** is the uniform-width alternative. It widens all 750 beams to 850 mm and also has zero flags in these checks. The uniform 800 mm and 750 mm trials leave six and 60 shear failures, respectively. Widening the additional 634 beams changes mass and stiffness without a demonstrated system benefit in this screen.

The trial preserves the member end actions and gravity shear, then updates section geometry, interpolated column-face actions, clear spans, apex mechanism, detailing and joint strength. Wider columns both shorten the clear span and shift the section checked. A new model must account for the extra dead load, mass, stiffness, concrete overlaps, damper movements, shifted gussets and changed lateral demands. Recheck column clearance, bar anchorage, bundles, hooks, confinement, constructability, slab collectors and all affected cage clashes. Never substitute these schedules into existing earthquake inputs as evidence of compliance.

## Reproduction and scope

Use the repository revision 2a6a36e2, the original local source files and the conda analysis environment. From the repository working directory, run the following two commands with the folder paths resolved for the local copy. Use a separate fresh results directory for a repeat.

```
python -B ../outputs/JointFix550/Reserve/beam_reserve.py ../outputs/Common550_CHS406x20_P36 ../outputs/Slab_Transfer_550/NET_235303/Screen_235303.json
python -B ../outputs/JointFix550/Reserve/tables.py reserve B850C1450_1550 U850C1450_1550
```

**Source.csv** identifies the model and design hashes. All 343 combination folders are read. The isolated 25% frame checks are solved again, including sway. Their maximum absolute force discrepancy is below 6 × 10⁻⁹ kN. The baseline must reproduce saved bar arrangements and each beam and column use to 1 × 10⁻⁸. **Sensitivity.csv** consolidates all cases. B widths apply only to the 116 selected beams and U widths apply to all 750 beams. **Beams**, **Columns** and **Joints** give the schedules for evaluation. Bars such as 18T25 / 2L mean 18 bars total across two layers. Hoop notation gives legs, diameter and pitch in mm. The clear gap screen uses 41 mm to the hoop inner face and the larger of one bar diameter or 25 mm. It omits splice and three-dimensional congestion. Joint checks retain the project’s roof exception and nominal joint-steel assumptions.

## Sources and limits

- [DUDBC NBC 105:2025](https://dudbc.gov.np/pages/building-code/), §§1.3 and 3.6.1, Annex A §§4.1 to 4.4, printed pp. 60–73. The capacity shear uses 1.0D + 0.5L simply supported gravity and 1.4 times the end moment capacities divided by the clear span. This is a distinct check from the full D + L gravity benchmark. IS 456:2000 §§26, 38–41 and Tables 19–20 provide the companion section model in rc_section_design.py.
- NBC Annex B §6.2, printed p. 94, gives 1.1 × 1.25 × 2.0 for the earthquake component of axial load and moment. No yield cap appears in those equations. Its application to this hybrid RC and steel system requires a documented interpretation. Only the project’s adjacent-member mask is used. Crosswise beams stay at 1.0. Local NBC PDF SHA-256 is 9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e.
- [AISC 341-22 §F2.3](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=123), printed pp. 9.1-69 to 70. The 0.30 share here uses the nominal yield projection from the existing project sensitivity. A full SCBF application must determine expected tension and compression, postbuckling strength, end restraint, applicable exceptions and lateral bracing. Neither the 0.54 nor the 0.30 calculation establishes those strengths. No full-NLTHA envelope was used.
