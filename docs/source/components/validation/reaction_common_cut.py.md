# Six-DOF mapped gravity reaction and common-origin audit

Canonical module: `components/validation/reaction_common_cut.py`

## Ownership and workflow

This independent pure-Python diagnostic compares **solved** globally mapped ETABS analysis/object joint reactions and OpenSees reactions with a shared physical origin, as a controlled alternative to judging only FZ total. This module does not own any OpenSees model assembly or CSI API queries, and it never changes model restraints or boundary stiffness. Existing source mapping remains with `components/gravity/etabs_reaction_support_filter.py`.

The source model must be documented by exact SHA256, explicit case `1. DL + LL`, global axes, verified/native provenance, and the precise `PRIMARY_32`/ `WALL_TRANSFER_44`/ `EXTRA_21` partition. Every mapped point requires a complete six-DOF solved reaction, coordinates and unique source mapping. Missing data fail closed; ETABS object-joint zeros are **not** imputed as free analytical joints.

## Equations and output

For each joint, the common-origin moment is `M_origin = M_joint + (xyz-origin) x F_joint`. Signed six-DOF results are summed with `math.fsum`, and separate pointwise absolute errors prevent cancellation from masquerading as agreement. `compare_ablation` explicitly compares four controlled saved solver configurations with the same source EDB, ETABS reference, origin and node mappings but different model hashes. A configuration with the smallest discrepancy is not automatically valid.

## Test / engineering gates

`tests/test_reaction_common_cut.py` tests six-DOF transformations, changed origin, duplicate mappings, incomplete sources, hashes, saved CSV and forced-mismatch scenarios. The CI job is `.github/workflows/six-dof-common-cut.yml`.

**Not verified:** original native EDB and internal ETABS analysis shell edge/MPC forces; source-identical shell formulation, offsets, restraint topology, true physical wall-base cut and structural engineering tolerance. See `REVIEW_MAIN/01_GRAVITY/20261121_REACTION_RAYLEIGH_INDEPENDENT_EVIDENCE_GATE.md`.

[REF source: native ETABS `JointReact` and six-DOF support work; no new NBC equation introduced.]

## 2026-12-03 — six-component pointwise closure diagnostics

Every group now retains local nodal and common-origin signed residual sums, maximum absolute residuals, RMS residuals and the critical mapped pair per component. The legacy group totals and local L1 values remain unchanged; the new signed sum is computed directly from paired differences with math.fsum, rather than subtracting the two aggregate totals. This exposes cancellation, and the scaled RMS avoids intermediate squared-residual overflow. Tie-breaking uses the first mapped pair, and empty groups have null pointwise statistics. The CSV appends six local residual columns; existing Difference columns remain common-origin residuals. Nonfinite translated resultants and residuals fail before report generation. Units follow the existing DOF order (three kN, three kN m); no mixing force and moment norms. No tolerance is inferred, no restraints/loads/stiffness changed, and neither a matching group sum nor the new metrics constitute structural acceptance.

Regression: cancelling six-component errors, translated moments, empty groups, CSV local residuals, and overflow rejection in tests/test_reaction_common_cut.py. Native ETABS/OpenSees pair, frame station crosswalk and physical interface cut verification remain pending. No runtime speed claim; this is a correctness/evidence extension.


## 2026-12-04 — reuse residual vectors during pointwise aggregation

[REF components/validation/reaction_common_cut.py `_pointwise_metrics`] The diagnostic reads each validated local or common-origin vector once per group and transposes the six components before reduction. Component order, row order, `math.fsum`, scaled RMS and first-mapped tie selection are retained.

Baseline Git `6074cd1e8121bbb5a999230a23ae512315df9a22`. Windows x64, conda-forge Python 3.12.14, Intel Core i9-14900HX. In-process warm measurements used nine alternating batches of 800 calls per version. The synthetic case used 32 primary and 44 transfer pairs with signed forces and moments and a nonzero reference origin. For row index `i` from 1 to 76 and component index `k` from 0 to 5, the source used `(i + 2*k) * (-1)**k` and the comparison added `(-1)**i * ((i+k)%7 + 0.125)`. Joint coordinates were `(i%10, i//10, 0) m` and the origin was `(1, -2, 0) m`.

| Measurement | Before | After |
|---|---:|---:|
| Pointwise metrics on all 76 synthetic records | 0.171 ms | 0.130 ms |
| Complete synthetic common-origin report | 1.541 ms | 1.464 ms |
| Complete report peak Python allocations | 157,264 bytes | 166,512 bytes |

Serialized outputs were exactly identical on the full synthetic case and the 32 matched physical reactions from the native ETABS 23.2 / OpenSees `1. DL + LL` comparison. The latter payload omits the unpaired transfer points. The extreme finite value test also produced exact serialized parity. The regression counts reads of both residual vectors and checks a tied maximum. The focused test file returned 14 passed and 8 subtests passed. Package runtime and native solver speed are outside the measured scope.

An independent replay of the three wall-base groups on the fresh source tables reproduced an 8,024.059 kN gap between ETABS integrated pier and raw shell-end vertical totals. The source EDB and archived OpenSees result were hash-verified. Wall-cut equivalence, the recovered constraint force attribution and engineering acceptance remain open. [CSI Auto Edge Constraints](https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Shell/Auto_Edge_Constraints.htm) · [Native evidence checkpoint](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/406)

Recorded by OpenAI Codex desktop.

## 2026-12-05 — current-main reconciliation

See [current review evidence](../../../review/ledger/20261205_SIX_DOF_RECONCILIATION.md). Independent isolated helper replay confirmed exact serialized parity on 28 synthetic fixtures and one vector read per residual. Median 0.149182 → 0.118888 ms on 76 rows; full native verification and production CI separate.
