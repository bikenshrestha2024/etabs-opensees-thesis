# clause_01_scope_definitions.py — source documentation

**Python source:** [components/nbc105/clause_01_scope_definitions.py](../../../../components/nbc105/clause_01_scope_definitions.py)
**Git baseline content SHA:** NEW (added 2026-11-21; not in the baseline)
**Subsystem:** NBC 105:2025 clause modules
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
The module owns Part 1 scope, 42 glossary summaries, 68 notation entries, and the §1.5 SI units. Numeric entries cover the dual-system frame share, soft-storey and flexible-diaphragm thresholds, the design basis earthquake fraction, ductility and overstrength ratios, eccentricity, and the common response-spectrum damping reference. It also maps printed pages 1–9 to PDF pages 22–30. The same definitions and notation are displayed by the converter and both linked Studio desktop editions. [Clause matrix](../../../nbc105/clause_01_scope_definitions_matrix.md) · [Shared desktop reference](../ui/nbc105_part1.py.md)

## Source, inputs, units
Transcribed 2026-11-21 from page images of the user-supplied PDF (PDF pages 22-30; the foot numbers 1 to 9 were checked). The printed notation has no unit column: only g (m/s^2) and H (m) print a unit; the other units are derived from §1.5 (kg, m, s, Pa, N) and flagged `SI_DERIVED`, loads whose unit cannot be fixed are `NOT_STATED`. Threshold helpers take any consistent unit (stiffness, deformation, shear) and use strict `<` / `>` where the text says "less than" / "more than" and `>=` for "at least". Printed-page notes: Wi is printed "Seismic weight at level I;"; Aw is "Area of Web" here but an effective wall area in §5.1.2 (matrix finding F2).

## Outputs and failure conditions
`scope_check` can return `IN_SCOPE`, `SPECIALIST_LITERATURE`, `MATERIAL_NOT_LISTED` or `OUTSIDE_GEOGRAPHIC_SCOPE`. Its optional `in_nepal` flag defaults to true for compatibility, while the desktop reference asks the user to select a location. `MATERIAL_NOT_LISTED` identifies a material that §1.2 does not list. `notation` raises `KeyError` for absent symbols. Invalid types or out-of-range inputs raise `ValueError`. To include the mean-stiffness test for a soft storey, pass three positive stiffnesses in `three_above`.

## Research and standards
NBC 105:2025 clause 1. See the [research reference register](../../../00_RESEARCH_REFERENCES.md).

## Regression acceptance
`python -m pytest tests/test_nbc105_clause01.py tests/test_nbc105_clause01_parity.py -q` (notation pinned page by page, scope, thresholds on both sides of each limit, rejections, parity) and `python tests/verify_ref_tags.py`. Unit tests only; no native ETABS/OpenSees run. See [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
