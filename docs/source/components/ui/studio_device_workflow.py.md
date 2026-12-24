# FVD sizing, ground motions and solver comparison

The fifth tab compares the seven model-bound readiness diagnoses and
opens the selected model's evidence, wall sets and nonlinear form.
Candidate counts come from matching saved snapshots of model data and
configuration. Each candidate still requires review. The [elastic preload
check](../../../../tools/kobe_recovery/layout_preload.py.md) is an independent
diagnostic. It does not populate the signed P-Delta or nonlinear approval fields.
For longer benchmarks see [Kobe replay](studio_kobe_replay.py.md).

[Source](../../../../components/ui/studio_device_workflow.py) · [Operating guide](../../../programs/OPENSEES_STUDIO.md)

## What the window operates on

Module 01, Module 37 and the Direct OpenSeesPy dock in both linked Studio editions dispatch `FVD_MOTIONS`. The same Tk form opens for the selected model. The form stores links and choices in the case diagnostics folder. Files and hashes in these links are local. No private model, record or workbook belongs in Git. Rebinding to a different model requires an explicit selection. The associated layout folder must contain M0 through M6 with matching parent model and configuration digests.

Tab 4 starts [damped NLTHA runs](studio_damped_nltha.py.md) and opens directly as `DAMPED_NLTHA`.

## Common inverted V

The calculation calls [inverted_design.shared](../../../../tools/kobe_recovery/inverted_design.py.md) on the existing reduced study. It checks the three basis files, source hashes, midpoint inventories, common grid, sensitivity envelopes and recorded orientations. It independently matches input hashes and component durations for all twelve model/coefficient combinations to the linked register. The archived comparisons end at the shorter component duration. Loma Prieta spans 39.975 and 39.980 s. The 0.005 s difference is visible in the motion table. No accelerogram is altered.

The research grid uses nominal Cd of 4,800, 5,000, 5,200 and 5,471 kN/(m/s)^α with factors 0.85, 1.00 and 1.15. Three layouts × four coefficients × three factors × eight pairs × two orientations give 576 historical reduced histories. Minimize the largest nominal centre drift among coefficients satisfying all three layouts. The assumed travel limit is 125 mm including 10 mm allowance. The supplemental force check uses the larger of the maximum internal force and 1.15 Cd (1.30 v_max)^α with an assumed limit of 3,000 kN. The speed multiplier is a sensitivity assumption. See the linked study for sources and applicability boundaries.

| Layout | Proposed legs | Centre drift % | Bound kN | Travel mm | Supplemental kN | Remaining kN |
|---|---:|---:|---:|---:|---:|---:|
| M2 | 20 | 1.00875 | 2,645.10 | 41.75 | 2,937.78 | 62.22 |
| M4 | 20 | 1.00602 | 2,432.34 | 39.68 | 2,701.48 | 298.52 |
| M6 | 40 | 0.87462 | 2,505.72 | 37.50 | 2,782.98 | 217.02 |

All three use the research choice Cd = 5,200, K = 362,478.46 kN/m and α = 0.40 per leg. The archive is tied to older structural models. A current layout must independently match the two host endpoints, both sides of the supporting beam and the upper midpoint at 3.8 m rise and 3 m horizontal projection. M2 and M4 use storey 13 and M6 also uses 25. Only a proposal is saved. This check cannot establish brace removal, effective extension stiffness, device qualification, joint resistance or high-drift accuracy. See [OpenSeesPy ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) for the constitutive inputs. The sizing choice comes from the study.

Tab 7 holds [My own checks](studio_own_checks.py.md), which a user can run without an assistant.

Tab 8 holds [Reports and sources](studio_results.py.md): saved reports, curves and comparisons, and the clause or paper behind every check.

## Checked interface results

On 22 December 2026 both history forms received the full eight-pair selection and then Kobe alone. Both kept preliminary mode. The 48-device SLS case is a separate elastic tower with supplemental links. Its drift screen follows NBC 105:2025 §5.5.3, printed p. 37. No result from that case authorizes a production run.

| Pair | Newton s | GUI Krylov s | Speed ratio | Max absolute device force change kN | Max absolute drift ratio change |
|---|---:|---:|---:|---:|---:|
| XY | 54.22 | 20.36 | 2.66 | 0.00371 | 1.38 × 10⁻¹¹ |
| YX | 54.80 | 20.29 | 2.70 | 0.00273 | 3.15 × 10⁻¹¹ |

These single measurements cover ten 10 ms transient steps per method and exclude setup and gravity. The [benchmark](studio_kobe_replay.py.md) uses the same integration and convergence settings. [Krylov–Newton](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) uses maxDim 5 here. The comparison requires matching case inputs, direction, method, time stamps and 48 force plus 100 edge drift channels. It cannot predict the runtime or accuracy of a full nonlinear campaign. Verify the complete strong-motion interval, energy, member responses, support reactions, equilibrium and conditioning before changing a production method.
