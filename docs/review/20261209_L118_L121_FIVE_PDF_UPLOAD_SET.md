# L118–L121: five uploaded PDFs (four distinct papers) — 2026-12-09

Status: SOURCE_CHECKED only. No native ETABS or OpenSees run; no model default changed; nothing here is NBC 105:2025 acceptance.

| ID | Paper | Full DOI | Read |
|---|---|---|---|
| L118 | Bhandary, Paudyal, Okamura 2021, Environ Earth Sci 80:459 (uploaded twice, identical SHA-256) | 10.1007/s12665-021-09754-9 | READ (16 pages; figures via captions) |
| L119 | Lamichhane et al. 2025, Geoenviron Disasters 12:15 | 10.1186/s40677-025-00320-0 | READ (23 pages; figures via captions) |
| L120 | Chaulagain et al. 2015, Nat Hazards 78:583–602 | 10.1007/s11069-015-1734-6 | READ (20 pages; figures via captions) |
| L121 | Amini and Rezaee 2026, Innov Infrastruct Solut 11:549 | 10.1007/s41062-026-02940-3 | READ (18 pages; figures via captions) |

## Where the values went
`components/sections/verified_source_values.py` (Task 11 block, 476 keys) and `components/sections/nepal_site_and_ssi_literature.py` (helpers, 21 tests).

## Findings the thesis should know
- Kathmandu measured building periods (0.33–1.92 s, 7–19 storeys) are far below the 0.1N rule; the NBC 105:2025 empirical period is unchanged here.
- Lamichhane quotes NBC 105 (2020), not 2025. Its per-city PGA statistics are a spread across studies.
- Amini and Rezaee's closed-form Te is not reproduced from their printed inputs (about 5.04 s against 4.71 s); other printed errors listed in the module doc. Treat the paper as a qualitative SSI sensitivity reference. The thesis foundation is fixed (32 supports).
- Bhandary's printed tag counts and Table 1 labels are inconsistent (24 green in Table 1 against 6 printed).

## Not done
Native Windows/Spyder runs; Research4Life access; the Kramer (1996), Takai 2016 and other second-hand sources were not read.
