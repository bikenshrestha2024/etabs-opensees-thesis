# tools/factor_single_source_parity.py — source guide

**What:** for every copy of an NBC 105:2025 or IS 16700:2023 factor that a module derives from the single source, a table row with the value read at import time, the constant it must equal, the locator ID, the code, clause, table, printed page and PDF page, and PASS or FAIL. Writes `FACTOR_SINGLE_SOURCE_PARITY.csv`, `.xlsx`, `.docx` and `charts/05_single_source_parity.png`.

**When:** after any change to [components/nbc105/constants.py](../../../components/nbc105/constants.py), to a module that derives a factor, or to [CODE_VALUE_LOCATORS.csv](../../../engineering/registry/CODE_VALUE_LOCATORS.csv): `python tools/factor_single_source_parity.py --out docs/validation/<folder>`. Exit code 1 if any row fails.

**Why:** the author verifies each value line by line against the printed page. [audit_load_purpose_firewall.py](audit_load_purpose_firewall.py.md) proves no active file retypes a factor; this tool proves every derived copy still equals the printed value.

**How:** imports the modules and reads the listed attributes; a row passes only when copy, constant and registry value are equal (`==`, no tolerance). The list of copies is written in `_copies()`; a new derived copy must be added there.

**Sources:** NBC 105:2025 §3.4 Table 3-1 and §3.6.1 Eq. 3.6(1) with its S multipliers (printed pp. 19-20, PDF pp. 40-41), §3.6 lambda and §3.6.2 (printed p. 20, PDF p. 41), §5.2 Table 5-1 (printed p. 30, PDF p. 53); IS 16700:2023 §7.2(d) (printed p. 7, PDF p. 9). PDF SHA256 values are in the locator registry.

**Where:** test `tests/test_nbc105_factor_single_source.py::test_parity_tool_passes_every_copy_and_catches_a_wrong_one` (all rows pass; a patched wrong value is reported with its locator ID).

**Limitations:** checks values, not use: it does not prove a module applies the factor to the right load (the firewall purposes are tested in `tests/test_nbc105_load_case_purpose.py`). Inline products (`_T5_1["storage_live"] * storage`) and the combination rows built inside functions (`clause_03`, `design_checks`) are covered by the firewall audit and the unit tests, not listed here. The IS 16700 §7.2(d) pattern maps in `eq_pdelta_case_contract` and `eq_pdelta_initial_tangent` are listed. Status `SOURCE_CHECKED` for the values only; no solver run, not engineering acceptance.
