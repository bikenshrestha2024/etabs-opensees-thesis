# Gravity, ESM, MRSM, modal and nonlinear modules: how they connect (2026-12-11)

Generated check: [matrix](20261211_MODULE_CONSISTENCY_MATRIX.md) / [json](20261211_MODULE_CONSISTENCY_MATRIX.json), tool [`tools/build_module_consistency_matrix.py`](../../tools/build_module_consistency_matrix.py), test `tests/test_module_consistency_matrix.py`. Inputs are the saved results of the 2026-12-10 runs on the same model (SHA-256 prefix `e57279466f780998`). Nothing was recomputed.

| Chain | Result |
|---|---|
| Modal to MRSM | same model hash, support case PHYSICAL_32, seismic mass policy SOURCE_DISTRIBUTED, gravity profile SEISMIC_SOURCE, ULS; mass participation 91.73 % (X) identical. |
| ESM to MRSM | reference ESM base shear 29,849.62 kN equals the MRSM reference; the scaled MRSM base shear equals it (NBC 105 §7.5 force scale 1.337). |
| Gravity | total reaction balance error 2e-9 % against 0.5 %; applied 286,419.76 kN. This is a balance of the model's own loads, not native ETABS acceptance. |
| Seismic weight against gravity | Table 5-1 weight 284,691.56 kN against full gravity 286,419.76 kN: +1,728 kN (+0.6 %, fixed-node weight). Different cases by design. |

## Why the periods differ (this closes the period question)
| Period | Value | What it is |
|---|---|---|
| Rayleigh X / Y (NBC 5.1) | 1.703 s / 2.401 s | equivalent-static period of the linear gross-shell model; the Y value is the "2.4012 s linear" period used to size the FVD |
| Modal candidate X / Y | 1.705 s / 2.401 s | same linear model, largest directional participation |
| Adopted design period X / Y | 1.703 s / 1.922 s | lesser of Rayleigh and amplified empirical (NBC 5.1) |
| ETABS | 2.427 s | source model |
| Nonlinear initial modal | 2.0055 s (Y first), X first 1.429 s | the fibre model actually run; different stiffness basis, so it is not comparable with the linear values |

So the 2.4012 s is the Y Rayleigh period of the linear gross-shell model, 2.0055 s is the first mode of the nonlinear model, and 1.4289 s is its X first mode. They answer different questions and need no further reconciliation beyond using the run model's period for the FVD K (done).

## Findings that need you
- ESM is required here for the MRSM base-shear scaling (NBC 105 §7.5), so it is computed and used for that. It is not a code-permitted design method for this building (§3.2.1: H 95 m, T1 above 0.5 s, irregular), which the ESM files label `diagnostic_reference_only`. Both statements hold: required as the scaling reference, not used for member design.
- The NBC 105:2025 PDF is not in this container (private copy, not committed by repo policy). The clause readings used here come from the earlier direct reading recorded in `docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md`; re-attach the PDF if you want me to re-verify any clause.
- Native ETABS equivalence (44 extra restrained wall-mesh points, 76 exported against 32 physical supports) is still NOT_VERIFIED in the modal, MRSM and gravity results.

Back to the [workflow hub](../00_NLTHA_WORKFLOW_HUB.md).
