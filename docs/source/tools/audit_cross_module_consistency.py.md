# Cross-module source consistency audit

Source: [audit_cross_module_consistency.py](../../../tools/audit_cross_module_consistency.py)

## Purpose

Static-only scan of active Python sources for shadowed definitions, cross-file
exact-body function clone candidates, versioned workbook literals and
owner-to-owner import links. It never imports app modules or runs ETABS or
OpenSees; clone groups are review candidates, not delete instructions. See
[ACTIVE_MODULE_INTEGRATION_AUDIT_20261122](../../architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md).

## Performance note

`scan_consistency` parses each source once and reuses that tree for the
shadowing, import-link, clone and version-literal passes. The clone
fingerprint (`_function_fingerprint`) no longer deep-copies every function
(including each nested function again inside its parent): it shallow-copies the
node, swaps the name and drops the leading docstring statement, then hashes
`ast.dump`, which only reads. The 25-node threshold uses subtree sizes from one
breadth-first traversal (`_walk_with_sizes`) that also yields the exact
`ast.walk` order, so output order is unchanged.

Invariant: the result is byte-identical to the retained reference
`_normalized_function`. Pinned by `tests/test_cross_module_fingerprint_equivalence.py`.

Measured (Python 3.12.3, Linux sandbox, cold process, real repository, median):
the cross-module owner-catalog test took 10.00 s before and 4.88 s after (7 runs
each); `scan_consistency` called directly took about 8.8 s before and 5.0 s after. The remaining dominant cost is `ast.dump` and the
separate `scan_source` parse in `tools/audit_live_output_writers.py`, which this
audit calls unchanged.

## Report refresh

The five named reports use the shared staged refresh. The JSON overview is published after the companion CSVs. [Publication guide](audit_report_publication.py.md)
