# M6 Direct review of the RC frame, walls and openings

**Use this model for comparative research with its assumptions stated. Resolve the wall material discrepancy before attributing response to project reinforcement or using local damage limits.** The physical assembly differs from the generic material report. The opening springs also derive their strengths from the same modal demand used to size them. A completed step or a balanced spring test cannot settle either question.

## What the highlighted nodes show

These three leading corrections in the archived Direct Kobe XY run lie on the concrete wall mesh. None is a frame endpoint, slab joint or centre shear spring. The two interior nodes sit at a change in the through-thickness material model. The jamb node has two adjoining panels on one side.

| XY rejection | Time at start and attempted increment | Leading correction | Position in metres | Incident wall elements |
|---|---|---|---|---|
| 97 | 3.300 s + 10 ms | 19514, UX +1.774 × 10⁻⁶ m | Storey 2, (13, 12, 6.85) | Area 556. Boundary 119716–17 and web 119721–22 |
| 98 and 99 | 3.305 s + 5 ms and 3.3075 s + 2.5 ms | 18676, UZ −8.060 × 10⁻⁸ and −5.028 × 10⁻⁸ m | Storey 24, (13, 6, 88.9333) | Area 407. Boundary 118494–95 and web 118499–500 |
| 103 | 3.310 s + 5 ms | 18787, UX −6.905 × 10⁻⁷ m | Storey 5, (14, 6, 15.9667) | Area 426. Boundary 118683–84, opening jamb |

Each listed boundary panel has 80% plan-width coverage. Its confined peak is 65.24 MPa on area 556 and 63.19 MPa on areas 407 and 426. These are assigned material properties. The table reports corrections to the last iterate on rejected trials. It gives no measured strain, crack width, permanent displacement or identification of the material branch responsible. [NormDispIncr](https://openseespydoc.readthedocs.io/en/latest/src/normDispIncr.html) tests the entire solution increment. Its largest component can fall below the tolerance while the norm still exceeds it.

The committed log reaches 3.310 s and 3.315 s after subdivision. The same rejected scans also flag the 40 links. Use the rollback and accepted finite-response checks before interpreting the link reports. Neither the leading degree of freedom nor the flags isolate the initiating cause. This is an XY observation only.

## Wall section actually assembled

The Direct builder intercepts calls requesting an E-SFI wall and installs 4,250 [ShellMITC4](https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html) elements with seven-layer [LayeredShell](https://openseespydoc.readthedocs.io/en/latest/src/LayeredShell.html) sections. The 600 mm wall plan comprises two 12 m X walls with two openings each and three solid 6 m Y walls. The model uses 925 shared wall and floor joints. Floor panels are elastic ShellDKGQ with a 0.25 bending factor and rigid in-plane diaphragm constraints.

| Input | Generic research assignment | Inputs used for the wall web and outer concrete |
|---|---:|---:|
| Concrete compressive strength magnitude | 45.00 MPa | 55.78 MPa |
| Concrete modulus | 33.54 GPa | 37.25 GPa |
| Reinforcement yield stress | 415 MPa | 402.72 MPa |
| Reinforcement ratio, local horizontal / vertical | 0.838% / 0.524% | 0.740% / 0.740% |

The difference arises because the shell factory independently calls [peer_single_source](../../components/nonlinear_time_history/material_source_sets.py) using the [specimen register](../../components/sections/verified_source_values.py). The numerical values above follow that call chain. The solver uses kN, m and s. Stresses in MPa convert to kN/m² by multiplying by 1,000 once.

- **1,250 web panels.** The [section factory](../../components/nonlinear_time_history/core_wall_history.py) uses [PlasticDamageConcretePlaneStress](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html) with default damage parameters and 2.315 MPa tensile strength. PlateFromPlaneStress provides transverse shear stiffness. Separate SteelMPF bars enter through [PlateRebar](https://openseespydoc.readthedocs.io/en/latest/src/PlateRebar.html) layers at 0° and 90° on each face.
- **3,000 boundary panels.** Outer concrete and steel retain those web materials. The middle layer uses [ConcreteCM](https://openseespydoc.readthedocs.io/en/latest/src/ConcreteCM.html) inside [FSAM](https://openseespydoc.readthedocs.io/en/latest/src/FSAM.html) with both embedded steel ratios set to zero. The external steel layers prevent double counting. Check cyclic shear transfer explicitly because FSAM also uses reinforcement in its dowel mechanism. The core modulus is 33.54 GPa, peak magnitudes span 59.60–67.77 MPa and the corresponding compressive strain magnitudes span 0.00855–0.01082. All 3,000 assignments mark ultimate strain unverified.
- **Independent thickness check.** For every boundary panel, 600 mm less the effective core and both outer concrete layers leaves 8.88 mm. This equals 600 × (0.0074 + 0.0074) mm of steel. The two generic ratios would give 8.17 mm. The section preserves area by varying core depth from 71.5 to 357.3 mm. The resulting outer concrete thickness also moves the steel layers. Check reinforcement depth and out-of-plane stiffness against a section with explicit cover and boundary widths.

[PEER 2015/12, Appendix B.3](https://peer.berkeley.edu/publications/2015-12) supplies specimen material inputs. The [Kolozvari, López and Massone model](https://doi.org/10.1016/j.engstruct.2023.116700) uses a [different macroscopic formulation](https://kkolozvari.github.io/E-SFI-MVLEM-3D/). Validation of that formulation does not extend automatically to this combination of layered shells, mixed concrete laws and steel placement.

For the two aligned openings, [Sanada et al. (2016)](https://doi.org/10.14455/ISEC.res.2016.89) provide a closer system-level check. Their W0, W1 and W2 cyclic specimens and finite-element analyses distinguish solid, single-opening and double-opening layouts. Reproduce the observed interaction of wall-base compression and beam shear, including the failure sequence, before transferring conclusions. The specimens are one-sixth scale and cannot supply this tower’s capacities directly.

## Frame behaviour

The [assembly](../../components/model/assembly.py) uses 5,100 beam segments and 450 columns with P-Delta transformations, [forceBeamColumn](https://openseespydoc.readthedocs.io/en/stable/src/ForceBeamColumn.html) and five [Lobatto](https://openseespydoc.readthedocs.io/en/latest/src/Lobatto.html) points per segment. Local compatibility iterations use 30 and 10⁻¹⁰. The archived Direct global test used 24 and 10⁻⁷. These controls address different equations.

| Trial section | Longitudinal bars and transverse reinforcement | Core peak in MPa | Strain magnitudes at peak / cutoff |
|---|---|---:|---:|
| 600 × 800 mm beam | 12 Ø32, two rows of six. Ø12 hoops with 2 horizontal and 6 vertical legs | 40.11 | 0.00364 / 0.01143 |
| 1,100 mm square column | 16 Ø32. Ø16 hoops with 5 legs each way | 57.04 | 0.00855 / 0.01032 |
| 1,250 mm square column | 20 Ø32. Ø16 hoops with 6 legs each way | 58.54 | 0.00898 / 0.01043 |

All three trial sections use 40 mm cover and 100 mm hoop spacing. The [fiber definitions](../../components/sections/definitions.py) use a hoop-centreline core, elastic torsion, [Concrete01](https://openseespydoc.readthedocs.io/en/latest/src/Concrete01.html) cover at 34.47 MPa and [Steel02](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Steel02.html) with 500 MPa yield, 200 GPa modulus and 1% hardening. The [core calculation](../../components/sections/mander_confinement.py) uses the smaller effective lateral pressure in the two directions. [Mander et al.](https://doi.org/10.1061/%28ASCE%290733-9445%281988%29114%3A8%281804%29) inform confinement. [Concrete04](https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html) supplies the actual cyclic law with 34.47 GPa initial modulus and no tensile arguments. The column residual stress field in the generic report is unused by that command. The 0.6 ultimate-strain coefficient and assumed tie behaviour require independent evidence.

This is a useful axial and biaxial bending model. Check beam and column shear separately. Verify hoop engagement, concrete strength basis, axial-load range, anchorage, slip and finite joint dimensions before interpreting ductility. [NIST GCR 17-917-46v3](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v3.pdf#page=33) discusses the joint assumptions behind special moment-frame models. The beam mesh contains 4,500 one-metre and 600 half-metre segments. The endpoint integration length therefore varies by a factor of two. Compare cyclic energy, curvature and crushing at constant physical hinge length under refinement, following the localization issue in [Scott and Fenves (2006)](https://doi.org/10.1061/%28ASCE%290733-9445%282006%29132%3A2%28244%29).

## Coupling beams

The [opening builder](../../components/model/lintel_beam_hinge.py) replaces each of 100 strips with two elastic Timoshenko halves, six stiff elastic arms and a central zeroLength spring. The original midpoint connects to the top joint, its duplicate to the bottom joint. Global Z carries nonlinear shear. The five remaining directions have finite stiffness. There are no interpolated top stations. The 2.0 m clear span and 1.5 m depth give a ratio of 1.33. The model implies a 2.3 m clear height within a 3.8 m storey. Verify this dimension and the 600 mm width against drawings.

- [PEER TBI 2017/06, Table 4-3](https://peer.berkeley.edu/publications/2017-06) informs the effective stiffness. The [implemented factors](../../components/sections/coupling_beam_hinge.py) give 0.0933 EcIg in bending and 0.4 EcAg in shear. The initial spring stiffness is 200 times the guided beam stiffness. Consequently the 0.00264–0.02294 mm yield slips refer only to that spring. Compare experiments against total chord rotation with pier movements accounted for.
- [Diagonal sizing](../../components/sections/lintel_diagonal_design.py) uses the 96-mode elastic steel-reference CQC shear to size a continuous trial steel area, then recomputes nominal resistance. All 100 rows give Vn/Vu = 2/1.74. The 370–3,213 kN range therefore follows assumed sizing. Obtain discrete bar sizes, inclination, development, confinement and an independent strength estimate.
- [Naish et al. (2013)](https://doi.org/10.14359/51686161) inform the backbone. The [Hysteretic](https://openseespydoc.readthedocs.io/en/latest/src/Hysteretic.html) inputs use symmetric branches, both pinching factors at 1 and both damage parameters and unloading exponent at zero. The [isolated reversal check](m6_shared_cycles.py) verified 25,000 balanced samples through the plateau ends. Post-peak cycling, stiffness loss, residual deformation and pinching remain unvalidated. [Poudel et al.](https://doi.org/10.14359/51732991) observed axial-restraint effects in beams with a 1.9 span-to-depth ratio. Test sensitivity to pier restraint and slab participation here before relying on the uncoupled shear spring.

## Recommended verification order

1. Capture the material arguments and layer stack actually installed in a separate new run. Reconcile source strengths, reinforcement depth and ratios with the intended design before changing any card. Repeat gravity, modal and response checks for each materially different assembly.
2. At the three wall locations, record synchronized accepted section strains and resultants on both sides of each interface, the adjacent header end actions and signed spring slip. Save the trial norm sequence separately. Compare a local displacement-driven patch with a refined patch under the same boundary history. A leading correction alone cannot distinguish wall damage, restraint, constitutive switching and solver sensitivity.
3. Verify actual cages and openings, then compare cyclic member and coupled-wall tests under documented axial restraint. Compare peaks, degradation, loop area, residual response and local strain distributions. Treat full-record numerical completion, physical validation and design acceptance as separate decisions.

## Audit trail

The [Direct wrapper](m6_direct_trial.py) calls the pinned revision builder. The checked sequence was `RevisionDriver/history.py::build`, `wall_element`, `Run_Export5_Layered_Core_Transfer.py::LayeredSectionTags` and `Run_Export5_Confined_Layered_Wall.py::section`. The [trial domain](../../components/nonlinear_time_history/taylor_native_research.py) installs the [frame detailing trial](../../components/nonlinear_time_history/research_building_materials.py) before the wall calls are intercepted.

For reproduction, match the archived SHA-256 prefixes for model `2e3886d6ef8f`, builder `5a6acf2836ea` and demand `12af4ccc65a3`. Compare the assembly receipt, material assignment, confined panel register and cyclic check summaries. Join the rejected scan by attempt to its iteration row, then use ordered source panel connectivity and the area-to-solver map. Confirm recovery against the committed clock. The source EDB digest is absent. This is an inspection of code and archived results. It adds no solver run, material change or engineering approval.
