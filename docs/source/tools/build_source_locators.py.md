# Register of papers and building codes

[Source](../../../tools/build_source_locators.py) · [Test](../tests/test_source_locators.py.md) · [Lookup](../components/validation/source_locators.py.md) · [Register to read](../../../LITERATURE/SOURCE_REFERENCES.md)

Joins every place that is already recorded in this repository with title, authors, year and DOI of its source. The script opens no PDF and guesses nothing.

```powershell
python tools/build_source_locators.py --xlsx REPORTS/STUDIES/SOURCES/Papers_And_Codes.xlsx
python tools/build_source_locators.py --check
```

| File | Holds |
|---|---|
| `LITERATURE/SOURCE_REFERENCES.csv` | One row for each source, with all its clauses, tables, figures, equations and pages |
| `LITERATURE/SOURCE_LOCATORS.csv` | One row for each place, with the original wording and the files that use it |
| `LITERATURE/SOURCE_REFERENCES.md` | The same to read |
| `REPORTS/STUDIES/SOURCES/Papers_And_Codes.xlsx` | The same in Excel, with a sheet of open items |

## Where a page comes from

| `Page_basis` | Meaning |
|---|---|
| `RECORDED` | The page stands in the evidence |
| `SAME_PLACE` | Another citation names one page for the same table, figure or equation of the same source |
| `NBC_REGISTER` | Page on which the clause, table or figure of NBC 105:2025 starts |
| `MISSING` | No page is recorded |

`LITERATURE/CODE_PAGES.csv` holds pages that were looked up in the document itself. They appear with the evidence `DOCUMENT_CHECK`. A range runs from the page with the heading to the page on which the text of the clause ends. The file also gives the step between printed page and PDF page, so the other printed pages of the same document get their PDF page. The PDF page is that of the web edition and can differ in another file.

To add a page, open the document, write one row with the clause, table, figure or equation as it is cited, the printed page, the PDF page and the use in own words. Do not copy text from the document. Then run the script.

A place without a page has one clause, table, figure or equation in each row. A place with a page keeps the items together that the evidence gives with that page.

## Rules

- Title, authors, year and DOI come only from `MASTER_LITERATURE_INDEX.csv`. Correct them there.
- Clauses and pages come from the registers and citations listed at the top of the script. Correct them there, then run the script again.
- L018, L021, L023, L176, L177 and L178 stay without places, because their publishers reserve text and data mining.
- The Excel file changes its checksum with every build. Update its row in `REPORTS/INDEX.csv`.
