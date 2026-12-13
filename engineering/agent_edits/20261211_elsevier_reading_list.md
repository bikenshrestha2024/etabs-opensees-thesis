# Elsevier / ScienceDirect reading list

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11.
- Added `tools/build_elsevier_reading_list.py`, `tests/test_elsevier_reading_list.py`, guide `docs/source/tools/build_elsevier_reading_list.py.md`, README link; outputs `LITERATURE/ELSEVIER_READING_LIST.{csv,json,html}`.
- Source: repo metadata only (DOI prefix 10.1016, 26 papers: 8 HIGH, 2 MEDIUM, 16 LOW). No PDF opened, no network, no new bibliographic data.
- Four topics with no Elsevier source in the repo (FVD temperature, FVD fatigue, wall boundary length, brace grade) are listed as search targets only.
- Excel copy is local (`--xlsx`); workbooks are tracked only under `excel/`.
