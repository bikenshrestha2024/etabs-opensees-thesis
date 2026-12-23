# Fixed core and seven linear layouts

Open [the trial workflow](../../source/components/model/core_trial.py.md) and [the shared controls](../../source/components/ui/opensees_studio_run_all.py.md). Select the saved layout in the main GUI or the launcher beside its Studio project. Use Run all checks, both limit states, gravity, signed combinations, IS initial, drift, MRSM, design and the result check. MRSM includes its modal reference. Open **Piers, loads & recorders** for the local comparison. A standalone native Run button uses that application's own model. Use the linked dock for the common OpenSeesPy analysis.

## Results on 24 December 2026

All seven models completed gravity, ULS and SLS ESM and MRSM, and the separate IS initial earthquake check. The maximum absolute vertical gravity residual was below 0.000001 kN. The lowest reported centred modal mass participation was 93.45% rounded. The Y drift values below are percentages. Counts refer to member checks within each layout. IS flags use the additional §8.5.8 screen. The width conflict column counts piers that cannot meet it by increasing width at fixed shear while retaining length/thickness ≥ 4.

|Layout|SLS ESM|SLS MRSM|ULS ESM|ULS MRSM|IS pier flags|Width conflict|IS header flags|Brace flags|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 | 0.284 | 0.160 | 1.882 | 0.859 | 62 | 44 | 64 | 0 |
| M1 | 0.237 | 0.146 | 1.396 | 0.741 | 54 | 34 | 60 | 0 |
| M2 | 0.284 | 0.160 | 1.883 | 0.860 | 62 | 44 | 64 | 0 |
| M3 | 0.237 | 0.146 | 1.399 | 0.741 | 64 | 44 | 64 | 0 |
| M4 | 0.262 | 0.153 | 1.637 | 0.794 | 66 | 44 | 60 | 0 |
| M5 | 0.233 | 0.145 | 1.386 | 0.755 | 72 | 48 | 72 | 0 |
| M6 | 0.261 | 0.153 | 1.626 | 0.798 | 72 | 48 | 60 | 0 |

[Gravity](Gravity.csv) · [Force, period, mass and drift](Direct.csv) · [Initial checks](Initial.csv) · [25 storeys](Storeys.csv) · [Geometry and member flags](Progress.csv) · [Frame sensitivity](FrameComparison.csv)

The 25-storey reference is 95 m high, has 32 physical supports, uses the original clear-beam weight convention and retains the wall-edge links. Ground class C, Z 0.35, I 1, Rμ 3.5, Ωu 1.4, Ωs 1.2 and 5% spectrum damping are project inputs. ULS ESM is a diagnostic base shear reference under [NBC 105:2025 §§3.2.1, 5–7](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf). The MRSM force multiplier does not scale the drifts. IS 16700:2023 §7.2(d), p. 7, uses 1.2D + 0.5L ± 1.5E here with NBC ULS static forces and both signs of 5% eccentricity per axis. No wind analysis or independent Indian seismic spectrum was supplied. The maximum initial amplification was 1.0258. The separate first-order NBC combinations produced 343 numerical results at all supports and 49 exclusions based on declared absence of snow, static liquid, earth pressure and vertical triggers.

## Fixed footprint and limits

All 100 openings per layout were retained. The end, centre and Y piers are 500, 750 and 700 mm thick respectively, with 1000 mm Y walls at storey 13. A 500 mm header replaces the 1600 mm trial at the same axes. This removes the 550 mm projection per side at the narrow support. It also raises beam stress. Against [the previous trial](../20261223_CORE_TRIAL/README.md), the additional IS tension flags fell from 512 to 452. 306 remain incompatible with thickening alone at those demands. None exceeded the M45 NBC pier ceiling of 4.159 MPa, using d = 0.8L and gravity plus 16 factored MRSM cases. The maximum was 3.551 MPa. The IS check uses half of the IS 456:2000 Table 20 ceiling for any observed tension and for coupling beams under IS 16700:2023 §8.5.8, p. 13. There are 444 beam exceedances even at gross depth.

[Annex A §§5.1–5.6, printed pp. 76–79](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99) separates pier shear and diagonal reinforcement. 620 of 700 beam checks triggered diagonals. 100 exceeded a supplemental wall-limit comparison. The 33° and 36-bar-diameter development assumptions are trial inputs. Straight projections fit but actual anchorage, interacting axial load, crossing cages, bearing and opening-edge steel remain unverified.

M1 uses 20 trial hot-finished Fe345 SHS 400 × 400 × 20 mm braces with ideal corners, based on the IS 800:2007 §7.1.2.1 buckling assumption. Maximum use was 0.840. Verify the product, buckling curve, connections and local stability. Other layouts keep their steel assignments. M2, M4 and M6 omit 20, 20 and 40 steel hosts respectively and credit no FVD damping. The common review assignment uses K 362478.46 kN/m, Cd 5200 kN/(m/s)^0.4 and exponent 0.4. These results cannot rank damper performance. The larger frame trial added about 44071 kN of storey dead load and increased peak pier and header stress in M1 and M5. It was excluded from the clear-beam comparison. Both frame trial controls use gross weights.

## Recovery and verification

The initial M6 design export failed on a nonfinite hoop ratio for columns 100 and 120. The original batch remains marked with that error. All seven strength reports and result checks were regenerated from the saved actions. [Annex A §§4.2.3 and 4.3(c), pp. 65 and 68–69](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=88) requires separate spacing and outer link checks. Trial selection now checks hoop feasibility first. Both 1250 mm columns selected 36 bars of 25 mm and six 12 mm legs at 100 mm hinge spacing with calculated outer link width 243.6 mm. Verify actual arrangement, transverse support and development on drawings.

The local report links 2415 recorder files and seven sets of design tables. ESM master motion is signed elastic response with gravity removed. MRSM design displacements and edge drifts are separate peaks. Avoid treating peak CQC forces as simultaneous. Earlier ESM rows for M0, M1, M3 and M5 were reproduced in both states to recover master motion with the original solver settings. Each of 14 saved Studio projects was checked for model, configuration, section links, support inventory, signed initial factors and companion results. Local source data and project paths stay outside Git. This series contains no LTHA or NLTHA verification, capacity certification or design approval.
