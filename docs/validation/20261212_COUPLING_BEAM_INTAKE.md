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
