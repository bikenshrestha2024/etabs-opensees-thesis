# ETABS native material/section/frame assignment crosswalk

**Canonical source:** [`components/validation/etabs_assignment_gravity_audit.py`](../../../../components/validation/etabs_assignment_gravity_audit.py)

## Function and evidence boundary

Read-only full native ETABS assignment XLSX extraction; checks Material List by Object Type, Section Prop, frame UniqueName, frame end offsets, insertion points and self-weight pattern. Compares original beam IDs, lengths, offsets and summed native beam weight with OpenSees source candidate. Rejects mismatched native totals before allowing source correction. Original workbook remains unchanged.

## Engineering acceptance

Source-file syntax and synthetic Python unit tests are separate from project-level ETABS↔OpenSees equivalence. Verification of the original EDB/Excel SHA, native 32-node support reactions, EQX/EQY/PDelta results, OpenSees solver convergence, and NBC 105:2025 acceptance remains **NOT VERIFIED** until original project evidence is generated and reviewed. Keep current filename schema and source code intact unless a complete tested migration is approved.

## Developer discipline

Read [canonical engineering rules](../../../../engineering/rules/CORE_RULES.md), current entry points and related tests before editing. Do not duplicate existing implementation, silently change physical loads or modify the original EDB. Record detailed run logs, source table names, units and files in one evidence folder. This guide documents current intended responsibility; it does **not** certify every branch or native case has been inspected.

## 2026-11-27 — assignment geometry cross-check

The existing native quantity audit now independently recovers original wall bottom edges and geometric candidate interpolation weights from the point, beam, column, brace, null-line, wall, restraint and edge-constraint tables. The classification preserves original point IDs and authored six-DOF restraints, requires exactly one edge, two null lines and an enabled source auto-edge assignment for an intermediate candidate, and explicitly marks unknown or ambiguous evidence. It never turns these weights into OpenSees MPCs, changes supports or redistributes solved reactions. Legacy quantity-only workbooks remain compatible. Native analysis element connectivity and actual constraint equations must be validated separately. The offset crosswalk additionally respects m/mm units; blank units retain the old mm convention for legacy inputs. Native model data are not committed.


### Analysis-generated edge topology cross-check

`audit_analysis_edge_constraints` cross-checks normalized analytical joint, frame/line and area connectivity against the original assignment workbook. The @LC name is not unique by itself: the full directed endpoints, parent source object, story, label, group and edge/segment identity are retained. Each observed group requires one parent segment, two directed segments per unique interior point, a unique corresponding analytical shell edge, enabled auto-edge assignment, and original/analytical coordinate agreement. The existing `audit_base_wall_edges` classifier provides independent base location candidates; each generated base edge must have physical endpoint candidates and each interior point must agree with its independent wall-edge candidate. Reports uncovered/ambiguous base points explicitly. Geometry weights are not evidence of native constraint DOFs, stiffness coefficients or actual constraint forces. This check does not assign restraints, redistribute forces or alter the source model.

ETABS v23 can emit the same directed parent segment once per intermediate point. The audit accepts a single parent row or the same parent row repeated to match the independently paired intermediate points. Duplicate intermediate rows, conflicting parent endpoints and unexpected repeat counts still fail. The output reports raw generated rows and repeated parent rows separately. The matching project assignment workbook and native ETABS tables passed with 1,632 generated rows, 133 repeated parent rows and all 44 base edge mesh points matched. See the [gravity discrepancy investigation](../../../review/ledger/20261130_GRAVITY_COLUMN_628_EDGE_INVESTIGATION.md).

`thin_shell_edge_operators(parent_start_m, parent_end_m, weight_j)` returns two global displacement maps in `Ux, Uy, Uz, Rx, Ry, Rz` order. ETABS 23.2 patch tests reproduced linear axial and twist interpolation and cubic Hermite transverse interpolation, including displacement–rotation coupling. The transposes map `Fx, Fy, Fz, Mx, My, Mz` at the edge point back to the endpoints by virtual work. The audit exports parent coordinates and labels the rule patch-verified. Whole-model MPC equivalence and actual constraint forces retain their own unverified statuses. [CSI edge constraints](https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Shell/Auto_Edge_Constraints.htm) · [OpenSees equation constraint](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/equationConstraint.html) · [Conservative load transfer, Farhat et al.](https://doi.org/10.1016/S0045-7825(97)00216-8)

## 2026-12-01 — docstring and citation pass

Added docstrings to 4 previously undocumented definitions.
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: Private helpers only; source geometry audit is not native MPC or equivalence evidence.
