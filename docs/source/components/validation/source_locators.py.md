# Look up a paper or building code

[Source](../../../../components/validation/source_locators.py) · [Test](../../tests/test_source_locators.py.md) · [Builder](../../tools/build_source_locators.py.md) · [Register to read](../../../../LITERATURE/SOURCE_REFERENCES.md)

Gives authors, year, title, clause, table, figure, equation, page and DOI of one source.

```powershell
python -m components.validation.source_locators "NBC 105:2025" --clause 5.2
python -m components.validation.source_locators L034 --table 3
python -m components.validation.source_locators 10.1016/j.engstruct.2021.112868
```

| Name | Gives |
|---|---|
| `find("NBC 105:2025")` | Sources that fit an ID, an older ID such as R07, a DOI, a title or an author |
| `places("L105", clause="5.2")` | Recorded places of one source. A clause also gives its sub-clauses |
| `citation(row)` | One line for the text or a report |
| `references()`, `locators()` | All rows of the two CSV files |

`page not recorded` means that the repository holds no page for this place. Open the original and add the page to the register that the row names under `Evidence`. Then run the builder again. Do not write the page into the CSV file by hand.

The module reads only. A citation shows where something stands. It does not show that the source was read in full or that the building complies.
