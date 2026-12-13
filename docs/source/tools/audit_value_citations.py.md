# Find a value in code, JSON or Excel

[Audit tool](../../../tools/audit_value_citations.py) · [Workbook builder](../../../tools/build_value_citations.mjs) · [Tests](../../../tests/test_audit_value_citations.py) · [Worked source checks](../../../LITERATURE/THESIS_VALUE_VERIFICATION.md)

Run the Python tool from a Git checkout with the repository dependencies installed. Choose a fresh local output directory. The optional workbook renderer requires Node and `@oai/artifact-tool` in its module search path. It reads only the generated JSON. Neither command changes a source file.

```shell
python tools/build_verified_values_register.py --check
python tools/audit_literature_code_map.py --check
python tools/audit_value_citations.py --output-dir ../citation-review
node tools/build_value_citations.mjs ../citation-review
```

`VALUE_CITATIONS.json` is the complete index. The filterable `VALUE_CITATIONS.xlsx` presents the same keys and locations. Keep both private alongside the working copy. Excel has limited numeric precision. The JSON retains original decimal strings and additional register fields.

1. Filter **Locations** by file. Code locations are one-based line numbers, JSON locations use JSON Pointer, and workbook locations give sheet and cell. The pointer for a JSON key and its value is the same.
2. Search **Values** for the exact key. Compare the printed and canonical units and check the value basis, original locator, recheck and comparison notes. A source can describe a specimen, a design limit or a different model. For example, `carreno.E` points to Carreño et al., [Table 12](https://doi.org/10.1061/%28ASCE%29ST.1943-541X.0002505), printed page 04019205-16 and PDF page 16.
3. For a mention without a key, use **Sources** for the publication metadata. **Files** also lists zero-match, unreadable and pointer-only files. Review those separately.

## Evidence and limits

The [live generator](../../../tools/build_verified_values_register.py) owns units, consumer comparisons, copy-specific page checks and the master bibliography. This tool extracts only numbered table and figure labels from the two locator strings. These can include competing or secondary references. Read the full text of both locator fields before applying a value. Blank fields and `Unrecorded` identify unavailable or inapplicable labels. A missing DOI can be normal for a code or institutional report. No PDF page offsets, missing figures or table numbers are inferred. The original literature has not been re-verified by this scan.

| Kind | What it shows |
|---|---|
| KEY_TEXT | An exact key occurs in text. It can be in a definition, comment, test, JSON key or formula string. |
| TEST_OBSERVED | The [runtime consumer index](../../../LITERATURE/Components/REGISTER_RUNTIME_CONSUMERS.json) records a module read during tests. No line number is available. |
| CATALOG_COMPARISON | A PEER patch card field has a registered comparison. Read the consumer expression and check status, including documented differences. |
| ID, DOI, STANDARD_EDITION | Potential mentions of catalogue IDs, known DOIs or NBC 105:2025. An element name or cell reference can resemble an ID. The [citation map](../../validation/LITERATURE_CODE_MAP.csv) supplies R-series aliases. R10 and L105 explicitly identify the same DUDBC edition. |

The scan reads working copies of tracked Python, Tcl, JS, MJS, HTML, batch, PowerShell, C, C++, JSON, XLSX and XLSM paths, including tests and historical copies. `head` records the Git base. Check file SHA-256 values for local changes. Source text, workbook formula caches, macro code, comments and raw model values are not exported. Workbook formula scanning covers quoted strings only. Dynamically assembled keys, references without an explicit identifier, untracked local exports and numeric literals require further review. No number is attributed to a paper by numerical equality. No native solver, project qualification or code acceptance follows from this report.
