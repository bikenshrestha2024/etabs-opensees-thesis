# tools/build_elsevier_reading_list.py

Builds the Elsevier / ScienceDirect reading list (DOI prefix `10.1016`) from `LITERATURE/MASTER_LITERATURE_INDEX.csv`, `REMAINING_VERIFICATION_LIST.csv`, `docs/validation/LITERATURE_CODE_MAP.csv` and the gap-plan candidates (L005, L018, L027, L030, L059).

- Outputs `LITERATURE/ELSEVIER_READING_LIST.{csv,json,html}` (tracked). `--xlsx PATH` writes a local workbook (workbooks are tracked only under `excel/`). `--gui` opens a tkinter viewer on Windows. The HTML file is a self-contained search/filter/sort page.
- Priority: HIGH = not read in full and an implementation candidate, or unimplemented and not marked BACKGROUND_ONLY in the index; MEDIUM = not read in full; LOW = already read. It orders reading only; it is not evidence about any model value.
- No network, no PDF opened, no bibliographic data invented. Topics with no Elsevier source in the repo (FVD temperature, FVD fatigue, wall boundary length, brace grade) are listed as search targets, not citations.
