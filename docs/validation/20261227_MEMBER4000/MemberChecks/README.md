# Member4000 wall, coupling beam, CHS and floor checks

This is a global sizing study. Local steel fittings, joint and bar routing, stud capacity and connection mass are outside this model. Each exported design retains `approved: false`. The reported ratios screen the assumptions listed below. They cannot establish complete code compliance or an NLTHA performance level.

## Reading the results

* **Summary.csv** gives one row per layout. Use the common wall and coupling columns for comparisons across M0–M6. The individual columns identify the layout-specific reinforcement choices that preceded the common design. Ratios greater than 1 are over the screened limit. The IS sensitivity and local 2 m pier count remain separate. Blank CHS fields indicate layouts without tube braces.
* **ByMethod.csv** lists maxima, critical members and force-case labels for factored gravity plus ESM and MRSM, with ULS and SLS reported separately. SLS checks here compare forces against the same member strength screen. Drift and serviceability must be reviewed separately. The signed actions follow the saved combinations. Components from response-spectrum envelopes take independent signs. No table of spectral peaks represents simultaneous time histories.
* **Common.json** gives one shared wall and coupling schedule for the seven model digests. The frame and device data live separately. **CommonWalls.csv** contains the wall schedule, **CommonCB.csv** the three coupling cage comparisons and **CommonUse.csv** the fixed-cage recheck of each layout. The wall cross-axis screen in CommonUse pairs the largest absolute transverse moment with the axial force extremes across cases, so its upper bound can exceed the per-method value. **Subset_*** folders, if present, identify interim calculations on fewer layouts.
* **Mi/Sources.csv** records the 49 gravity, static and spectral combination sources for each case. Opposite signs reduce to 25 paired action sets. **Mi/Walls.npz** holds the compressed wall actions used to create the common design. **Mi/Design.json** is a single-layout schedule. The individual CSV files preserve the governing cuts and the alternate cage and brace assumptions.
* The frame and damper checks are independent of this folder. The dynamic device force, velocity, stroke and dissipated energy require time-history results. The brace screen does not include damper forces from a nonlinear run.

## Separate stress sensitivities

**SideChecks.csv** gives counts and controlling cuts. **SideOver.csv** lists each exceedance. These follow the repository function `core_limits` (IS 16700:2023 §8.5.8 and IS 456 Table 20 as interpreted in that function). For M45 the function uses a 4 MPa limit. It halves that limit for coupling beams and for a pier whose axial envelope includes tension. The tension check is independent of the direct shear maximum, so it can select different load cases. The coupling comparison uses full section depth and is a lower bound on the stress for a smaller effective depth. These project sensitivities flag significant differences from the diagonal strength screen and need separate review if adopted.

| Stress sensitivity | Layout-member pairs above 1 | Peak | Controlling member |
| --- | ---: | ---: | --- |
| Pier with 600 mm overall width | 22 of 1,575 | 1.04931 | M6, Y6_Z4-8_X6-12 |
| Same pier set with 564 mm net concrete width | 114 of 1,575 | 1.11629 | M6, Y6_Z4-8_X6-12 |
| Coupling beam with 1,500 mm overall depth | 456 of 700 | 2.08444 | M5, X6_Z14.5_gap14-16 |

The two pier rows refer to the same locations. Do not add their counts. Summary.csv carries the gross-width sensitivity for continuity with the repository output. The primary RC wall strength screen uses 564 mm.

## Member assumptions

**Wall.** The 600 mm nominal wall consists of 282 mm concrete, 36 mm steel and 282 mm concrete. RC section strength uses 564 mm of concrete. The plate shares nodes with the concrete shell. The RC actions exclude the plate force. Plate stresses are estimated from compatible strain using the steel-to-RC stiffness ratios. The older expression *plate share* in project field names denotes that force ratio, rather than a percentage of total force. No plate capacity is added to the RC section capacity. The model treats each connected wall as a single wall with openings for its overall aspect ratio, with 375 pier cut records for 225 pier-storeys and 100 explicit coupling-beam records per layout. Each 2,000 mm local end pier has length/thickness of 3.33 against a minimum wall ratio of 4 if classified independently. The fixed openings remain unchanged. This local classification needs review. [NBC 105:2025, Annex A §§5.1(3), 5.2–5.3, 5.6](https://giwmscdnone.gov.np/media/files/NBC_New_wwiyvhp.pdf).

**P36.** The screening shear strength uses 0.90 × 0.60 × 345 MPa × steel area. This expression is conditional on adequate restraint. The composite buckling, boundary and connector requirements remain unverified. The combined plate screen uses the repository's interaction model for a rectangular plate, including a shear reduction. It is a separate engineering assumption. The common schedule uses the maximum pier shear and the ULS stiffness ratio as an upper bound for every case. ByMethod uses the applicable ULS or SLS stiffness ratio and one combination at a time. [ANSI/AISC 341-22 §§H6.5b–d and H6.6, Eq. H6-1](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178).

**Coupling beams.** The 600 × 1,500 mm beams span the fixed 2,000 mm openings. Each diagonal group is screened against the larger of direct shear and twice the end moment divided by span, with the corresponding axial force. The group area follows the project implementation of [NBC 105:2025 Annex A §5.5, Eq. 5.5.2(b) and Fig. 5-1](https://giwmscdnone.gov.np/media/files/NBC_New_wwiyvhp.pdf). The axial correction, equivalent moment-to-shear conversion and ±0.1° sensitivity are project checks. R96 adjusts the original diagonal angles at floors 3–5 and 25. Reserve changes the diagonal bar groups and angles. Each layout uses the same selected schedule. Nominal face cover, bar pitch and hoop-area checks are geometric screens. The cage routing and development into the jambs remain outside this study.

**Braces.** The ribless 406.4 × 20 mm CHS uses 345 MPa yield strength, with tension yielding and compression buckling from the project IS 800 §6.2 and §7.1.2.1 routines. The main check assumes a 5 m work-point length and K = 1. The shorter clear length is supplied as a sensitivity only. Neither length demonstrates actual connection restraint or a cyclic failure hierarchy.

**Slabs.** The project panel procedure uses 140 mm M45 slab thickness, 800 mm beam widths, Fe550 bars and saved panel area loads, with 1.5 kN/m² accessible roof live load and 4.0 kN/m² live load elsewhere. It checks 350 panels per layout including gravity strength, deflection and vibration. It uses the project IS 456 Table 26 moment coefficients and IS 16700 vibration check. A panel ratio is distinct from a shell stress, diaphragm or collector check.

## Reproduction

Use the project Python environment from the repository root. Keep assertions enabled.

```powershell
python -B ../outputs/Member4000/MemberChecks/test_checks.py
python -B ../outputs/Member4000/MemberChecks/check.py M0 M1 M3 M5 M2 M4 M6
python -B ../outputs/Member4000/MemberChecks/check.py common
python -B ../outputs/Member4000/MemberChecks/side.py
```

The scripts reject unfinished cases and check the model, combination identities, supports, geometry and action coverage before writing results. No global analysis is launched from this folder. The common step uses only the seven new archives, the corresponding model files and their release markers.
