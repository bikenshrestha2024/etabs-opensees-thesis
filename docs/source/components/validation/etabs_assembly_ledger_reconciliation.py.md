# ETABS assembly-ledger reconciliation

**Canonical source:** [`components/validation/etabs_assembly_ledger_reconciliation.py`](../../../../components/validation/etabs_assembly_ledger_reconciliation.py)
**Run it with:** [`tools/audit_etabs_assembly_ledger.py`](../../tools/audit_etabs_assembly_ledger.py.md)
**Evidence:** `docs/validation/20261128_V125_ASSEMBLY_LEDGER_RECONCILIATION.json`

Compares the V125 OpenSees property/element/load audit workbook with ETABS `Joint Reactions` sums.

* `read_audit_tables(path)` streams the sheets Scope, Nodes, Solver elements, Elements and mappings, Pattern ledger and Properties read-only (`reset_dimensions`) and parses the JSON cells (`node_tags`, `coordinates_m`, `properties`).
* `beam_end_offset_weight(nodes, solver_elements)` finds the beam length that lies inside column joints. A beam object is the `BEAM` segments sharing one `key`; its ends are the nodes used once. An end is at a column joint when its coordinates, rounded to 4 dp, equal a `COLUMN` end node. Offset = column half side `sqrt(A)/2` divided by `max(|dx|, |dy|)` of the beam direction; weight = `A x gamma x offset`, with gamma the beam section's `weight` property in the workbook (24.9926 kN/m3 for the real beam section; 25 kN/m3 if a segment has none). Hand check: a 6 m beam of A = 0.48 between two 1.0 m square columns gives 2 x 0.48 x 25 x 0.5 = 12 kN.
* `ledger_vs_etabs(pattern_ledger, etabs_totals, offset_weight_kN)` takes OpenSees dead as every pattern except `Live`, the live ratio to ETABS Live, the dead gap to ETABS Dead, and the fraction of the gap the offset weight explains. Findings: `LEDGER_IS_SEISMIC_PROFILE_NOT_FULL_GRAVITY` (live ratio 0.3 within 1e-6) and `DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS` (explained fraction within 1e-6 of 1).
* `reconcile(audit_tables, etabs_totals)` returns the report with schema `ETABS_ASSEMBLY_LEDGER_RECONCILIATION_V1`, status `REFERENCE_ONLY_NOT_ENGINEERING_ACCEPTANCE`, `engineering_acceptance` and `native_self_weight_option` both `NOT_VERIFIED`.

A ledger that equals ETABS dead plus 0.3 x ETABS live is the seismic profile, not full gravity (1.0D + 1.0L, [read-first contract](../../../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md)). Where several columns of different size meet at a joint the larger half side is used. A matching gap explains where the weight differs; it does not show that ETABS self-weight options were verified.

## Behaviour notes

- **Beam unit weight.** gamma is the beam section's own `weight` (kN/m3) whenever it is not `None`; a section weight of 0 is honoured and never replaced by the 25 kN/m3 fallback. The fallback applies only when the section carries no weight.
- **Recorded in `beam_end_offsets`.** `gamma_kN_m3_used` (sorted set of gammas over the ends counted at a column joint) and `ends_using_fallback_unit_weight` (how many of those ends used the fallback). These are optional keys added to the existing `ETABS_ASSEMBLY_LEDGER_RECONCILIATION_V1` schema; the committed evidence JSON predates them and does not carry them until regenerated from the private workbooks.
- **Finding text.** `DEAD_GAP_EXPLAINED_BY_BEAM_END_OFFSETS` states only that the dead gap numerically equals the weight of beam length inside column-joint end offsets; the native ETABS Self Weight Option is not verified. The committed evidence JSON still carries the older wording until regenerated.
- **Live ratio.** If the ETABS Live total is zero, missing or not finite, `ledger_vs_etabs` and `reconcile` raise `ValueError` (`NOT_COMPUTABLE`); NaN is never written to the report.

## 2026-12-01 — docstring and citation pass

Added docstrings to 3 previously undocumented definitions.
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: Private helpers only; the reconciliation is reference evidence, not engineering acceptance.
