# Storey 3 literature-mapped Kobe diagnostic

The conventional 25-storey tower with its outrigger at Storey 3 was rebuilt from the existing transfer and run in Windows OpenSeesPy 3.8.0. The research assumptions apply to the transferred building elements. The selected source model geometry, element IDs, 100 openings, 32 physical foundation restraints, load factors and registered Soil C Kobe pair were kept. The 44 additional wall mesh points retain their existing topology without extra ground fixities. The solver starts each orientation from its own `SEISMIC_SOURCE` gravity state. The independent `GRAVITY_1.0D_1.0L` benchmark has a different purpose. [Prior model transfer and Kobe run](20261207_STOREY3_NLTHA_SHORT_EARTHQUAKES.md) · [NBC 105:2025 §5.2, Table 5-1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

## Applied values

| Component | Source and locator | Implemented assumption and range |
| --- | --- | --- |
| 3,300 beam segments | Marder, Motter, Elwood and Clifton, CYC, manuscript Figs. 1 and 5 and Tables 2–3, PDF pp. 5 and 10–12. [Paper](https://doi.org/10.1193/101717EQS215DP) · [Data and manuscript](https://doi.org/10.17603/DS2SQ2K) | 40.9 MPa concrete peak at −0.0014, 301 MPa longitudinal yield, four longitudinal fibers on each top and bottom face, 25 mm cover and 10 mm stirrups for fiber placement. The 320 × 720 mm specimen's eight D20 bars map to eight equivalent 28.87 mm fibers in the existing 600 × 800 mm section. Local Z is vertical on all 3,300 transferred beam segments. |
| 450 columns | Rodrigues, Furtado and Arêde, PC01-N19, Fig. 1 and Table 1, p. 04015085-2. [Paper](https://doi.org/10.1061/%28ASCE%29ST.1943-541X.0001345) | 27.92 MPa concrete peak, 575.6 MPa longitudinal yield and 195.98 GPa steel modulus. Fourteen perimeter fibers in the same five/four-bars-per-face arrangement, with shared corner bars. The specimen's fourteen D12 bars map to equivalent diameters of 34.08 and 38.73 mm in the 1,100 and 1,250 mm square columns. The 6 mm specimen tie diameter sets the assumed bar inset together with the existing 40 mm cover. Both cores use the unconfined envelope, and the transferred building gravity state supplies the axial loads. |
| 112 conventional steel braces | Salawdeh and Goggins, Table 1, G2, p. 334. Goggins, Broderick, Elghazouli and Lucas, Tables 1–2, pp. 979–980, provide the experiment behind the numerical idealization. [Numerical paper](https://doi.org/10.1016/j.engstruct.2012.07.036) · [Test paper](https://doi.org/10.1016/j.engstruct.2004.11.017) | 285 MPa effective yield is a sensitivity for all conventional braces. The smaller G2 specimen's measured coupon yield was 251.6 MPa and full short-section mean was 324.1 MPa. The existing 350 × 350 × 16 SHS, 210 GPa elastic modulus and pin-ended axial `corotTruss` remain the building inputs. The `Steel01` hardening ratio is the prior 0.01 assumption. The 20 outrigger, 36 belt and 56 cap assignments are exact-ID candidate reporting groups. |
| 3,400 wall panels | Kolozvari, Orakcal and Wallace, PEER 2015/12, Appendix B.3, printed pp. 90–91 and specimen RW-A15-P10-S78. [Primary report](https://apps.peer.berkeley.edu/publications/peer_reports/reports_2015/webPEER-2015-12-kolozvari.pdf#page=104) · [Element formulation](https://doi.org/10.1016/j.engstruct.2023.116700) | 350 mixed panels carry both PEER web and boundary FSAM fibers. The web ratios remain 0.74% in each direction. The specimen boundary uses horizontal 0.82% and vertical 5.87%, with ConcreteCM compressive peak 72.255 MPa and vertical reinforcement yield 475.738 MPa. Boundary strength and reinforcement ratios are specimen transfers. |

The frame transfer preserves the specimen gross reinforcement ratio by multiplying each specimen bar's area by the project-to-specimen gross section area ratio. The equivalent bar diameter represents an integrated fiber area. Concrete01 post-peak strength and strain, the column peak strain of −0.002371, and the Steel02 transition terms follow the existing PEER-based frame template. The beam's inherited steel modulus is 199.948 GPa. Its Concrete01 initial tangent from the adopted peak is 58.43 GPa separately from the Marder measured 39.5 GPa secant to 0.4 of peak. The assumed frame envelopes do not reproduce the specimens' full cyclic response. [Frame override interface](../source/components/nonlinear_time_history/research_building_materials.py.md#role-specific-research-frame-overrides)

The wall boundary geometry uses the PEER analysis input's per-end ratio of 9/48, or 18.75%, on selected junction-side ends of solid wall piers. This gives bands 0.375 m wide on the junction side of the 2 m outer X piers and 1.125 m wide on each end of the solid 6 m Y walls. The declared 175 pier regions mapped 783.75 m² of confined elevation area to the panel-local axes. The other 3,050 panels retain the web law, including the opening headers. Opening jambs stay on the web law. Shegay C10 (Figs. 2 and 4, Tables 2–3) and the MR2 opening study informed that distinction. PEER Appendix B.3 supplies the active wall constitutive inputs. [Shegay et al.](https://doi.org/10.1061/%28ASCE%29ST.1943-541X.0002122) · [Massone et al.](https://doi.org/10.1016/j.engstruct.2018.10.038) · [Wall boundary mapper](../source/components/nonlinear_time_history/wall_boundary_mapping.py.md)

## Kobe results

Both orientations reached 0.100 s with 20 accepted Newton increments and zero rejected attempts or subdivisions. Each saved history includes the gravity-equilibrated time-zero state. The registered acceleration records have a 0.010 s digitization interval. OpenSees interpolated them to the 0.005 s integration step with an additional scale of 1.0. Independent readback checked A→X and B→Y in XY, B→X and A→Y in YX, and a maximum acceleration difference of 1.39 × 10⁻¹⁷ m/s² against source interpolation. Both orientations passed gravity equilibrium and reached 90% horizontal modal participation. The longest initial period was 2.1228 s, with Tn90 of 0.1548 s in X and 0.1433 s in Y. The research damping target was 2.5%.

| Orientation | Peak roof travel (mm) | Peak interstorey drift (%) | Peak horizontal base shear (kN) | Gravity wall time (s) | Transient and response capture (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| XY | 0.26387 | 0.0007991 | 720.312 | 230.8 | 182.5 |
| YX | 0.26508 | 0.0009596 | 580.461 | 302.1 | 143.9 |

Each peak is the maximum absolute value across the two horizontal axes at the accepted states. The run records signed roof and storey displacement, interstorey displacement and drift, six support reaction totals, local frame end forces and moments, brace axial force and extension, and wall panel edge actions and travel for the 7,262 recorded elements in each orientation. The saved response package includes the accepted histories and force–displacement and moment–curvature curves. Only the conventional lot was executed.

The four roof displacement–base shear traces were monotonic through this window. The largest equal-curvature branch gaps in the recorded section-1 curves were 0.803 kN·m for a beam and 0.125 kN·m for a column. The largest equal-travel wall edge force gap was 7.919 kN, and the largest conventional-brace axial force gap was 0.00027 kN. These branch comparisons describe the response paths under bidirectional excitation. The highest nominal steel yield fractions were 23.51% for beam section 1, 9.80% for column section 1, 9.48% for the outrigger candidates, 6.39% for the belt candidates, 17.41% for the cap candidates and 3.22% for the tracked first wall macrofiber. The frame calculations bound section steel strain from the native axial strain and biaxial curvature. The brace calculations include the gravity force. The wall check covers one boundary macrofiber. The screened channels supply no evidence of plastic steel cycling in this window.

The saved short-case summaries emitted a legacy Fe500 label. The bound material assignment records the applied 301 MPa beam and 575.6 MPa column Steel02 yield inputs. Subsequent runs with explicit frame overrides identify that basis in the case summary.

## Shegay C10 archive check

The DesignSafe model package contains the C10 `wallDriver.tcl`, `staticFiles/modelMaterial9.tcl`, `staticFiles/modelGeometry9.tcl`, and `Results/Dtop.out` and `Results/RBase.out` recorder histories with 75,485 paired, finite rows. The driver uses a planar distributed-plasticity `forceBeamColumn` model with distinct Concrete02 cover and confined concrete, Steel02 with MinMax strain bounds, and separate shear response. Geometry lines 6–17 give confined-core limits of 29.61–43.31 in at each end of the 88.58 in wall. This is 347.98 mm per confined core, or 15.47% of the total modeled length. The PEER Storey 3 bands use the different, whole-macrofiber definition from Appendix B.3. The C10 fiber-section materials and dimensional basis remain an independent benchmark. [C10 OpenSees model archive](https://doi.org/10.17603/DS22951)

The analysis archive contains processed strain and elongation readings for C10 and `Hysteresis Moment Reducedx10.xlsx`. Its `C10!W2:X3` and `Summary!D6:E7` report signed moment peaks of +4,684.41 and −4,475.14 kN·m at +3.1548% and −2.9246% drift. These are worksheet-specific processed peaks. Their mean absolute magnitude, 4,579.78 kN·m, differs from the paper's Table 7 mean peak base moment of 4,622 kN·m. Retain each with its selection basis and preserve the separate incorrect-axial-load and reload channels when aligning the published model with the test. [Shegay et al., Tables 5 and 7](https://doi.org/10.1061/%28ASCE%29ST.1943-541X.0002122) · [DesignSafe PRJ-1607](https://www.designsafe-ci.org/data/browser/public/designsafe.storage.published/PRJ-1607/)

## Reproduction and evidence

Use `31_DIRECT_EXISTING_NLTHA.py` in the matching Windows Python environment with the transferred model folder, the registered Kobe A/B components, `--event Kobe --variant-id THIRD_STOREY_STEEL --limit-state ULS --trial-duration-s 0.1 --dt-s 0.005 --component-history all`, and a fresh output folder. Supply the input set through `--material-overrides-json`, `--wall-openings-manifest`, and `--wall-boundary-manifest`. With `--response-package` the launcher packages the completed orientations and records the package digest. The local inputs and raw histories stay with the private project evidence. Each orientation's `Research_Material_Assignment_V161.json` records the actual values, and `Material_Model_Binding.json` binds the assignment by SHA-256. One initial attempt was stopped in gravity after checking local beam axes. The corrected input places the top and bottom fibers at fixed local Z and runs them along local Y.

## December 8 component comparison export

Module 33 republished the existing paired conventional diagnostic with the SHA-bound topology candidate file. Each orientation includes 3,300 beams, 450 columns, 20 conventional outrigger brace candidates, 36 belt-truss candidates, 56 cap-truss candidates and 3,400 wall panels. The response ZIP contains 15,120 building rows, 305,004 component history rows, 762,888 curve points, 21,328 branch checks and 42 wall-base cut rows. The input clocks and CSV digests were verified. [Export commands](../source/components/nonlinear_time_history/lot_comparison.py.md#export-topology-candidates-and-the-wall-base-cut)

| Saved component response | Maximum across Kobe XY and YX |
| --- | ---: |
| Beam end shear / bending | 144.27 kN / 515.78 kN·m |
| Column end shear / bending | 108.51 kN / 214.15 kN·m |
| Outrigger candidate axial force / extension | 564.98 kN / 0.03629 mm |
| Belt-truss candidate axial force / extension | 381.07 kN / 0.02099 mm |
| Cap-truss candidate axial force / extension | 1,037.91 kN / 0.00160 mm |
| Wall-panel bottom-edge horizontal shear / bending | 336.50 kN / 625.24 kN·m |

Each value is a separate absolute peak. Member actions include the gravity state. Brace extensions are measured from the gravity state. For concurrent force and deformation, read the recorded row at the same element, end or direction and accepted time.

The wall base cut sums all 76 base **panels** about global `(0, 0, base_z_m)`. The corresponding support model still has 32 physical foundations. The exported cut contains total wall actions, and the increments below subtract each orientation's own time-zero action. Independent summation of the native lower-edge nodal force and moment vectors matched all six cut components through the 42 accepted states within 2.33 × 10⁻¹⁰ in their recorded units. The Excel table also matched the archived CSV.

| Orientation | Peak wall cut ΔFx (kN) | Peak wall cut ΔFy (kN) | Peak wall cut ΔMx (kN·m) | Peak wall cut ΔMy (kN·m) |
| --- | ---: | ---: | ---: | ---: |
| XY | 613.10 | 193.22 | 2,052.17 | 8,526.57 |
| YX | 243.31 | 487.07 | 5,177.90 | 3,374.22 |

The conventional source passes the lot mapping check and has zero active devices. Applying the FVD and BRB lot checks to that source gives a mismatched device mapping in each case. The measured and published device references and the exact fields for separate building lots are recorded in the [FVD and BRB literature basis](20261208_DEVICE_LOT_LITERATURE_BASIS.md).

## Full-record Kobe interruption and restart

The first full attempt with these literature overrides wrote 375 XY building states, including gravity at time zero, through **1.870 s** on the requested **40.940 s** clock. It logged 374 accepted increments, zero failed attempts and zero subdivisions. The last solver log entry was at 08:27:11 Nepal time on December 8. Windows logged a power-off request and subsequent power transition at 08:27:12 and 08:27:15. YX had yet to start. Treat this XY prefix as interrupted numerical evidence. [Verification record](../../engineering/agent_edits/2026-12-08/storey3-kobe-restart-and-device-literature.json)

An independent readback compared its first 21 building states and 152,502 component rows through 0.100 s with the saved XY diagnostic. The clocks, source IDs, recorder columns and nonempty-channel coverage agreed. The largest building differences were 7.83 × 10⁻⁷ kN in vertical support reaction and 4.57 × 10⁻⁷ kN·m in support moment. The largest scalar panel differences were 1.28 × 10⁻⁵ kN in bottom-edge vertical force and 4.54 × 10⁻⁶ kN·m in bottom-edge moment. Readback used the saved values and kept the two runs' original bytes.

| Peak within the interrupted XY prefix | Value | Accepted time |
| --- | ---: | ---: |
| Roof Y displacement magnitude | 22.214 mm | 1.700 s |
| Storey 13 interstorey Y drift magnitude | 0.02986% | 1.725 s |
| X base shear magnitude | 11,613.1 kN | 1.870 s |

The fresh managed run starts from gravity and uses the same checked material overrides, source-bound matched Kobe pair, 0.005 s nominal step and full component recording. Publication checks both final accepted clocks, uses the bound 20/36/56 topology groups and includes the 76-panel common-origin wall-base cut. The accepted histories and receipt remain with the private Stage 38 run. The two full endpoints and the three-lot comparison are open.

## Open engineering checks

Column tie spacing and confinement, beam and coupling-beam detailing, wall-jamb and junction reinforcement, and brace gusset stiffness, buckling, fatigue and fracture still need project detail or separately adopted benchmark assumptions. The current brace law models axial yielding. The 0.100 s window checks solver startup and recorder response. The verified FVD and BRB installation IDs and calibrated device assemblies are outside this conventional case.
