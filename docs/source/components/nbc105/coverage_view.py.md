# NBC 105:2025 coverage view

[Source](../../../../components/nbc105/coverage_view.py)

Read-only summary used by the Studio and main GUI coverage form. It combines the
heading-level source index (`docs/nbc105/source_coverage_register.json`, 235 sections for
Clauses 1–10 and Annexes A–C) with the sentence-level normative register (1,417 rows),
both read through [compliance_coverage.py](compliance_coverage.py.md). It returns the overall status,
per-clause and per-annex counts (sections, sections with a test, register rows and how many
are implemented and tested or still manual), the 13 mandatory gates, and every section with its
printed page, approval state, test and the evidence it still needs.

Everything is a count of what is indexed, tested or open. The status stays
`NOT_CERTIFIED_SOURCE_AND_NATIVE_EVIDENCE_OPEN`, all mandatory gates are `OPEN` and no
section is treated as approved by this view. A passing test or an implemented row does not
approve a clause. See [the coverage ledger](compliance_coverage.py.md) for the gate definitions.
