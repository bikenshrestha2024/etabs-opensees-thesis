# Nonlinear wall and reinforcement audit

**The installed M0 and M2 walls match the intended parent mesh and reinforcement for the recorded 0.120 s Northridge XY trials.** Each saved run covers 49 states, including gravity at zero time, out of a 39.96 s record. No new solve was performed. The other five layouts have input checks only.

## What the records show

[InputMaps.csv](InputMaps.csv) checks the seven released models and configurations against their source hashes and the [common design](../MemberChecks/Common.json). The independent check uses coordinates at one-micrometre resolution. It derives the opening and pier boundaries from the plan, the two 3.8 m storeys and 23 ordinary storeys. All seven have 225 piers, 100 headers replacing 200 source panels, 3,200 plated wall panels, 3,386.40 m² total face area and 1,354.56 m² of end strips. The two opening lines remain at y = 6 and 12 m.

[Installed.csv](Installed.csv) compares each accepted startup with its scheduled beam, column and wall reinforcement. Both models match all 3,750 frame segment assignments for section dimensions, longitudinal bar counts and area, hoop diameter and spacing, and confined core law. The 100 recorded hinge strengths agree with the individual diagonal steel areas and angles. Native wall tags and node order agree with the original 3,200 quadrilaterals after accounting for the E-SFI upper-node reversal. Every P36 plate tag maps to the same source panel as its concrete wall. Steel ratios on the net concrete equal the scheduled gross ratios times 600/564.

| Check | M0 | M2 |
|---|---:|---:|
| E-SFI-MVLEM-3D / ASDShellQ4 plates | 3,200 / 3,200 | 3,200 / 3,200 |
| End-zone panels / web panels | 1,150 / 2,050 | 1,150 / 2,050 |
| Largest wall bar stress magnitude, MPa | 34.399 | 34.445 |
| Largest absolute P36 section shear, kN | 119.697 | 119.820 |
| Largest plate shear residual, kN/m | 0.0000554 | 0.0000585 |

The native panel and steel strains agree within 1.1 × 10⁻¹⁵ for both directions in all 16,000 strips per model. At each of four plate integration points, the initial elastic relation is N₁₂ = t G γ₁₂, with G = 200 GPa / 2.6. All three saved envelopes per component were checked, giving 38,400 force and strain pairs per layout. Dividing where |γ₁₂| exceeds 10⁻⁸ gives 35.99997–36.00003 mm across both models. This independently checks the in-plane thickness in these low-strain trials. It cannot establish post-yield behavior, buckling restraint, slip or physical transfer.

## Limits for thesis use

* The inventory field `shells_with_confined_ends` in the saved runs counts 3,200 available material pairs. Actual panel assignments come from `wall_edge_panels_by_shell` and the five strip labels per mapped shell. Only 1,150 panels carry end-zone material. All-end confinement adds confinement assumptions to 132 piers without required end bars. The two 282 mm concrete leaves and their ties still need separate detailing checks.
* The specimen values in `Research_Material_Assignment_V161.json` describe the research template. The designed wall tags, frame fibre reports and model-bound schedule supply the M45 and Fe550 assignments. Peak stresses in these trials cannot establish steel yield strength. The installed evidence uses the [study-specific section adapter](../Smoke/nonlinear.py) for bar placement, hoop grade and diagonal angles. It cannot verify an unrelated launch or subsequently edited code.
* The [elastic split mesh](../Interface/Projection.md) has 3,400 wall elements and additional transfer links. Equality of source geometry and end-zone lengths does not establish matching local actions between meshes. The geometry preflight reports all 3,400 source quads, including areas 354 and 482, as geometrically valid. No independently checked ETABS opening schedule was supplied.
* No CHS brace is active in either diagnostic. Full history, steel brace behavior, nonlinear cyclic response, wall-opening classification and connection checks remain separate.

## Reproduce

Run `python -B ../outputs/Depth650_4000/WallAudit/audit.py` from the repository using the project interpreter and the retained case and smoke-test files. The script uses NumPy and the standard library. [Artifacts.csv](Artifacts.csv) lists hashes for the reviewed data. [ReviewSources.csv](ReviewSources.csv) captures the code present at review. [Installed.csv](Installed.csv) preserves the original run-time hashes from the diagnostic receipts. The runner has changed since these histories. [SHA256.csv](SHA256.csv) covers this note, script and audit tables.
