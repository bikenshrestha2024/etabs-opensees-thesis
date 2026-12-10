# etabs_equivalence_report.py.md — per-module engineering source guide

**Source:** [etabs_equivalence_report.py](../../../../components/validation/etabs_equivalence_report.py)

Evidence-gated exact semantic-key comparator. Exposes configurable research screening tolerances, zero-reference absolute thresholds, explicit PASS/FAIL/NOT_COMPARABLE/MISSING_ETABS/MISSING_OPENSEES states. Generates Excel with result records, case/status summary and profile charts; source file read-only. No automated NBC code certification. Uses openpyxl; tests/verify_etabs_direct_equivalence.py.

**Contract and engineering restrictions:** See [full ETABS API equivalence guide](../../../validation/etabs_direct/README.md). ETABS spectrum methods, envelopes, damping, eigenmode pairing, point coordinates, seismic mass, CQC and NBC §§7.3–7.5 must be independently reconciled. Numeric tolerance is not a structural design PASS.

**Verification:** GitHub Linux mock API regression; native Windows ETABS v23 integration and actual ETABS/OpenSees numerical validation remain NOT RUN. Keep source files private/local and preserve original SHA256 evidence.

## Workbook publication

The exporter saves the workbook beside its destination under a temporary `.xlsx.tmp` name. The shared publisher opens it read-only, verifies the expected worksheets, and atomically replaces `ETABS_OpenSees_Equivalence.xlsx`. A failed save, verification, or replacement preserves the previous workbook. Review archive collectors exclude the temporary suffix. [Shared workbook publisher](../gravity/workbook_publishing.py.md)

## V24 — numeric and tolerance safety (2026-11-15)

The evaluator now insists on the canonical eight distinct semantic key fields; refuses non-dictionary policies and tolerance overrides, unknown metric names, booleans, nonnumeric/NaN/Inf or negative limits; validates the finite scalar of **every** OpenSees row before matching (including cases with no ETABS counterpart); and rejects nonfinite differences and percentage overflow. Previously ETABS references were checked, but OpenSees NaN could flow into the comparison/Excel status. The output retains `NOT_COMPARABLE` unless the required physical-source assumptions are explicitly approved; numerically passing thresholds are research screens only, not NBC certification. Regression: `tests/verify_etabs_direct_equivalence.py`.

## 2026-12-01 — docstring and citation pass

Added docstrings to 3 previously undocumented definitions and verified [REF] tags to 2 public symbols (`evaluate`, `export_excel`).
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: Tolerances are research screening limits, never NBC 105:2025 acceptance criteria.
