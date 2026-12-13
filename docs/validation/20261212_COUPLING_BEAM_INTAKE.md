# Coupling-beam and short-wall literature intake — 2026-12-12

Status: bibliographic intake and targeted technical review; NOT project qualification. Ten source PDFs were opened and their byte fingerprints calculated locally. The source PDFs and local manifest are not published in the public repository. This review keeps all eight existing publication IDs and introduces only two IDs. It does not claim complete equation/figure verification.

## Canonical source crosswalk

| ID | Publication | Source locator and use | Disposition |
|---|---|---|---|
| L112 | Naish, Fry, Klemencic & Wallace (2013), Reinforced Concrete Coupling Beams—Part II: Modeling | [Existing digest](../../LITERATURE/PAPER_DIGESTS/L112_digest.md); Tables 1, 3–5, Fig. 5; stiffness, anchorage flexibility, rotation and residual strength | Existing; prior digest matches supplied file; Part I not supplied |
| L180 | Vu, Li & Beyer (2014), Effective stiffness of reinforced concrete coupling beams | [Existing digest](../../LITERATURE/PAPER_DIGESTS/L180_digest.md); Eqs. 22–23, 27, 30–31; Tables 3–5 | Existing; prior digest matches supplied file; equivalent stiffness candidate |
| L181 | Galano & Vignoli (2000), Seismic Behavior of Short Coupling Beams with Different Reinforcement Layouts | [Existing digest](../../LITERATURE/PAPER_DIGESTS/L181_digest.md); Tables 1–2 and Figs. 6–10 | Existing; layout-sensitive cyclic response and monotonic rotation benchmark |
| L182 | Mihaylov & Franssen (2017), Shear-flexure interaction in the critical sections of short coupling beams | Eqs. 1–6, Tables 1–2 and Fig. 12 | Existing; conventional short-member strength benchmark, not hysteresis |
| L183 | Mihaylov (2019), A kinematics-based approach for the shear strength of short fibre-reinforced concrete coupling beams | Eqs. 12–20, Table 1 | Existing; FRC-specific strength, no assumed fibres in project |
| L184 | Fathalla & Mihaylov (2022), Simplified Three-Parameter Kinematic Theory for Shear Strength of Short Reinforced Concrete Walls | Eqs. 1–20, RF0 calculation and Table 1 | Existing; whole short-wall strength check, not a mesh-panel constitutive law |
| L185 | Souza & Breña (2020), Simplified nonlinear analysis of reinforced concrete coupling beams subjected to cyclic loading | Tables 2–3, Figs. 3–8 | Existing; monotonic ATENA2D envelope comparison, reuses L188 tests |
| L186 | Abood, Al-Kamal, Muhodir, Al-Abdaly, Bernardo, De Domenico & Imran (2025), Coupling Beams’ Shear Capacity Prediction by Hybrid Support Vector Regression and Particle Swarm Optimization | Table 1, Sections 2.4–4; CC BY notice on article first page | Existing; ML strength comparator, not physical constitutive law |
| L187 | Seo, Yun & Chun (2017), Hysteretic Behavior of Conventionally Reinforced Concrete Coupling Beams in Reinforced Concrete Coupled Shear Wall | Tables 1–3, Figs. 5, 8, 11 and 14 | New; conventional full-scale cyclic benchmark |
| L188 | Breña & Ihtiyar (2011), Performance of Conventionally Reinforced Coupling Beams Subjected to Cyclic Loading | Tables 1–2, Figs. 1–3 | New; original cyclic benchmark at ln/h 1.33 and 2.67 |

Bibliographic links and DOI keys are in the [master index](../../LITERATURE/MASTER_LITERATURE_INDEX.csv). Existing paper digests are retained. This is a selected-value review, not a substitute for full source reading.

## Selected component reference evidence

L187, Table 3 (printed p. 609): positive-direction reported test values. P is the paper's measured load, not automatically the building's local beam shear. Drift is the paper's percentage displacement measure, not automatically chord rotation or plastic rotation.

| Specimen | Yield load (kN) | Peak load (kN) | Failure drift (%) |
|---|---:|---:|---:|
| B-1-H | 737.04 | 877.5 | 2.84 |
| B-1-HA | 716.52 | 826.4 | 3.47 |
| B-2 | 737.27 | 841.2 | 1.48 |
| B-2-H | 803.84 | 888.6 | 2.37 |

Concrete cylinder strength 28.7 MPa (Section 4.2); ln/d = 908/540 = 1.68 (Section 4.1). The four specimens differ in wall anchorage, intermediate bars, U-bars and confinement; the U-bar layouts did not universally improve ductility. Reproduce each specimen's fixture and force/rotation convention before model comparison. Preserve positive and negative branches separately; missing negative failure data for B-1-H must not be invented.

L188, Tables 1–2 (printed pp. 667–668): measured beam shear in kN. All specimens have section width 250 mm and gross depth 380 mm.

| Specimen | Clear span (mm) | Effective depth (mm) | Measured concrete strength (MPa) | Measured yield shear (kN) | Measured maximum shear (kN) |
|---|---:|---:|---:|---:|---:|
| CB-1 | 510 | 340 | 39 | 414 | 478 |
| CB-2 | 1020 | 340 | 39 | 226 | 275 |
| CB-3 | 510 | 270 | 31 | 409 | 506 |
| CB-4 | 1020 | 340 | 30 | 142 | 240 |

CB-2 showed abrupt diagonal tension failure; CB-4 had much more ductile flexural behavior. CB-1/CB-3 tests did not fully capture the unloading branch at large deformation. The published Table 1 CB-4 bar count conflicts with Fig. 1 and its prose (two versus three No. 5 bars); verify before reconstructing the section. L185 repeats these same experimental specimens, so do not count them twice as independent evidence. L185 also reports inconsistent CB-2 numerical peak values (233.92 kN in Table 2 vs 259.84 kN in Table 3); do not resolve by averaging. Its monotonic analysis underpredicts deformation and is unsuitable as independent cyclic pinching/degradation qualification.

L181 Table 2 (p. 881) gives monotonic peak shear and ultimate rotation at 85% of peak: P01 conventional 223.9 kN / 0.05089 rad; P05 diagonal without individual confinement 239.3 kN / 0.06541 rad; P10 diagonal with confinement 241.1 kN / 0.06204 rad; P13 rhombic 200.5 kN / 0.08363 rad. These are specimen observations, not project acceptance limits.

L182 reports mean measured/predicted strength 1.12, COV 8.4% for 24 tests; L183 reports 1.08, COV 7.0% for 20 tests (Table 1). L184 reports 1.10, COV 10.5% for its 29 shear-governed specimens (Section 5). The RF0 wall example gives 1043 kN measured, 1037 kN predicted. The simplified wall model is intended for a/h <= 3, normalized axial compression <= 0.4 and concrete strength 20–60 MPa; separate sliding, instability and detailing checks are necessary. L186's 100-specimen data are a compilation; cross-study overlap must be addressed before any ML validation split. No model weights or design resistance are inferred from the article.

## Correct aspect-ratio convention

The [ETABS lintel confirmation](20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md) records 100 opening lintels, nominal clear span 2.0 m, gross depth 1.5 m, thickness 0.6 m. Thus ln/h = 1.333. If d = 0.9h is assumed solely for screening, d = 1.35 m and ln/d = 1.4815. Physical half-span/d = 0.7407. **Do not interchange these ratios.** L182 calls a the shear span but uses a = 1016 mm for Paulay specimen 312 and explicitly divides by a/2 in Section 4.2; its a/d is the full span/effective depth. L183 explicitly defines a as clear span in Table 1. L180 uses l/d, not ln/h; L181 uses its shear-span/depth ratio 0.75 for a 600 mm clear span and 400 mm gross depth. Consequently the earlier L182 exclusion based on a/d = 0.74 is not justified by that ratio alone. The corrected provisional ratio is in the L182 test range (1.11–3.05), but actual reinforcement, effective depth, axial restraint, material strength and governing mechanism are required. L112's main modeling study is still outside the project ln/h range; its short-beam fragility information does not establish a project-specific hinge law.

## Engineering follow-up and acceptance gates

1. Retrieve reinforcement schedules for W21/W22/W37/W42, actual bar geometry, anchorage, wall-pier connectivity and axial restraint; reconcile the ETABS opening and load-transfer mapping.
2. Reproduce reference stiffness and positive/negative cyclic shear–chord-rotation curves with source-specific boundary conditions, then compare initial/yield stiffness, strength, pinching, energy, degradation and failure mode. Convert force–rotation integral to work only using a work-conjugate force/displacement or moment/rotation pair.
3. Keep Vu's equivalent bending stiffness distinct from separately modeled shear and bond-slip flexibility; do not count the same compliance twice.
4. Compare the current E-SFI-MVLEM-3D panel model to a default-off coupling-beam hypothesis only after specimen qualification. Check gravity transfer, mass, wall connectivity, six-component forces, modal response, and M0–M6 NLTHA comparability.
5. Preserve NBC 105:2025 and existing engineering gates. No test result here establishes project IO/LS/CP, no project material or solver defaults are changed, and no native analysis has been run in this intake.

Previous [L182–L186 review](20261212_LITERATURE_BATCH_L182_L186.md), [literature governance](../../LITERATURE/CITATION_AND_PDF_POLICY.md), and [remaining reading register](../../LITERATURE/REMAINING_VERIFICATION_LIST.csv) remain applicable. Full equation and curve reproduction and native validation remain open.

## Tian 20-storey model comparison — 2026-12-13

Tian, Wang, Chan and Elghazouli's 20-storey modular-building model, published in *Structures* 83 (2026), 110869, provides a beam-to-wall connection example. The comparison uses the authors' released OpenSeesPy source and section input files. [Publication, DOI 10.1016/j.istruc.2025.110869](https://hub.hku.hk/handle/10722/382467).

| Check | Project Case 3 | Tian prototype |
|---|---|---|
| Arrangement | 100 wall-area lintels in four bays over 25 storeys. The native area export assigns `Wall 600`, material `M45`, to all 100. The source points give a 2.0 m clear span, 1.5 m gross depth and 0.6 m thickness, so ln/h = 1.33. | 42 two-node beams on two lines over 21 elevations, including two beams at the base with both ends fixed. The 6.0 m wall node separation in X and two 2.0 m longitudinal offsets give a 2.0 m beam-element length. [Grid and transform](https://github.com/ChrisTIAN-0520/20-storey-prototype-building/blob/main/Main_20storey.py#L59-L75), [beam coordinates](https://github.com/ChrisTIAN-0520/20-storey-prototype-building/blob/main/Function_20storey.py#L487-L528), [base fixities](https://github.com/ChrisTIAN-0520/20-storey-prototype-building/blob/main/Main_20storey.py#L365-L375). |
| Connection | Each lintel has two wall quads. Both end edges share their two node tags with adjacent wall quads. The three top-edge node tags are also floor-shell nodes. No lintel node tag appears in the frame elements. | Separate beam end nodes connect to the U-wall reference nodes using `rigidLink('beam')`. The links have a 2.0 m longitudinal offset and a 0.1 m transverse offset in the initial geometry. The active command constrains translations and rotations with small-rotation offset kinematics. [Wall reference nodes](https://github.com/ChrisTIAN-0520/20-storey-prototype-building/blob/main/Function_20storey.py#L159-L172), [link call](https://github.com/ChrisTIAN-0520/20-storey-prototype-building/blob/main/Function_20storey.py#L509-L528), [OpenSees rigid-link semantics](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidLink.html). |
| Formulation | The archived exploratory nonlinear model uses E-SFI-MVLEM-3D wall panels. The repository's optional elastic-shell lintel trial is a separate sensitivity case. | The standard 3D `dispBeamColumn` uses five Lobatto points and a single confined `Concrete01` patch with fourteen Ø10 `Steel02` longitudinal fibers. The public input rectangle spans 400 mm in local y and 900 mm in local z. Following the published transformation for the +X chord, local y is vertical and local z is transverse. The 900 × 300 mm² term in the shear input is therefore a separate area parameter. [Material declarations](https://github.com/ChrisTIAN-0520/20-storey-prototype-building/blob/main/Function_20storey.py#L77-L106), [beam section](https://github.com/ChrisTIAN-0520/20-storey-prototype-building/blob/main/Function_20storey.py#L454-L485), [section inputs](https://github.com/ChrisTIAN-0520/20-storey-prototype-building/blob/main/concrete_shear_wall_design.zip), [axis convention](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/geomTransf/Corotational.html). |

Tian's section aggregator assigns the same elastic spring to `Vy` and `Vz`. The standard 3D displacement-based element sets shear strains to zero and excludes those channels from its tangent. A single-element OpenSeesPy 3.8.0 check with the same transformation, fiber layout for concrete and integration rule used elastic fibers to isolate the shear input. Varying its shear rigidity from 10³ to 10¹¹ N left both transverse tip displacements identical for `dispBeamColumn`. The otherwise identical `forceBeamColumn` control responded to that variation in both directions. The prototype therefore supplies topology and a flexural fiber example, with no demonstrated deformable shear, shear strength limit, or cyclic shear degradation for the deep project lintels. [OpenSees 3D element source](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/dispBeamColumn/DispBeamColumn3d.cpp).

The Case 3 check joined the 100 registered source IDs to the ETABS element and node maps and native area-property audit, then matched all 200 quads to the archived Kobe exploratory model, its complete element map and its geometry preflight. All nine recorded isolated-model file fingerprints matched. The current local source EDB matched its recorded source-context fingerprint. The archive reports `UNVERIFIED_NO_MANIFEST` for the opening schedule. Shared nodes establish the saved OpenSees topology. Native ETABS analytical constraint and force transfer, project reinforcement and anchorage, and cyclic performance still require verification. [Lintel register](../../engineering/model_candidates/lintel_wall_objects.json), [ETABS confirmation](20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md), [wall assembly guide](../source/components/model/assembly.py.md).

Source blob IDs for the public review are `1ab5995c035f501c547397ac791a58b5959390b3` for `Function_20storey.py`, `09531f1c452ca488c1897a974a066cd6c4af338b` for `Main_20storey.py`, and `71d4d43d7ab57387ffcddd03e3916e0ae12deee4` for the section-input archive. The evidence covers source and topology checks and the isolated OpenSees element test. The project acceptance gates still require source-specific detailing, connection checks, and cyclic strength and deformation evidence before a line-element substitution can be qualified.
