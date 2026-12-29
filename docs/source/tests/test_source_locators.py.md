# Tests of the register of papers and building codes

[Test](../../../tests/test_source_locators.py) · [Builder](../tools/build_source_locators.py.md) · [Lookup](../components/validation/source_locators.py.md)

- Written locators are split into the right clause, table, figure, equation and page.
- Every source of the literature index has one row, with the same title, authors and DOI.
- No DOI appears twice, and every place belongs to a listed source.
- Clauses and pages of NBC 105:2025 agree with the normative register.
- Every row of `CODE_PAGES.csv` appears in the register with its page. AISC 341-22 and 360-22 have no place without a page.
- The PDF page follows from the printed page with one step for each document.
- A row marked `MISSING` has no page, and every other row has one.
- The six papers with reserved text and data mining have no places.
- The Excel copy holds the same number of rows.

```powershell
python -m pytest -q tests/test_source_locators.py
```
