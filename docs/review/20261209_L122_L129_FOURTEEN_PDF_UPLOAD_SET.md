# Fourteen-PDF upload, 2026-12-09: what was read, what was a duplicate

Status: SOURCE_CHECKED only. No native ETABS or OpenSees run, no model default changed, no code path of the thesis model touched.

| Upload | DOI | Result |
|---|---|---|
| s41062-026-02940-3 | 10.1007/s41062-026-02940-3 | Duplicate of L121 (same SHA-256 6b380e17...) |
| s12665-021-09754-9 | 10.1007/s12665-021-09754-9 | Duplicate of L118 (fc95851f...) |
| s40677-025-00320-0 | 10.1186/s40677-025-00320-0 | Duplicate of L119 (53bf3d89...) |
| s11069-015-1734-6 | 10.1007/s11069-015-1734-6 | Duplicate of L120 (49de2db2...) |
| s42107-025-01607-1 (Hope 2026) | 10.1007/s42107-025-01607-1 | L051, a second, different 26-page copy (ac566ab8...); register values found in it by text search (323 of 332); not re-read page by page |
| Alhaddad 2020 (Wiley) | 10.1155/2020/2589735 | L042, second copy (d061c223...); pp. 10-18 now read, reference list pp. 25-30 still unread |
| s11803-023-2209-5 | 10.1007/s11803-023-2209-5 | L122 Lak 2023, read |
| s13296-017-1201-1 | 10.1007/s13296-017-1201-1 | L123 Kim and Kang 2017, read |
| s41062-021-00645-3 | 10.1007/s41062-021-00645-3 | L124 Kavyashree 2022, read |
| s43452-022-00574-7 | 10.1007/s43452-022-00574-7 | L125 Xue 2023, read |
| s13296-014-0172-8 | 10.1007/s13296-014-0172-8 | L126 Kamgar and Rahgozar 2017, read |
| s40996-019-00246-2 | 10.1007/s40996-019-00246-2 | L127 Shayanfar 2020, read to the conclusions; reference list not read |
| s42107-019-00142-0 | 10.1007/s42107-019-00142-0 | L128 Kamgar and Rahgozar 2019, read |
| s42107-026-01674-y | 10.1007/s42107-026-01674-y | L129 Kasliwal 2026 review, PARTLY READ (Tables 3-4, case study and references not read) |

All eight new DOIs were confirmed on Crossref (title, authors, volume, pages).

## Findings worth knowing
- Kamgar and Rahgozar 2017: all three optimum-location polynomials reproduce an independent numerical energy optimisation, and Eq. 12 reproduces the three printed Table 1 rows. Rigid limits are 0.4417, 0.4903 and 2/3; the paper's Sect. 4.3 prints 0.677 for the last, a typo.
- Xue 2023: the lever-arm relations reproduce (f^alpha 1.231, f^(1+alpha) 2.462, Table 5 C = 4000/2^1.3); for a linear damper the support must be at least 3 times as stiff as the damper for 90 % working efficiency.
- Kavyashree 2022: the printed mass per metre does not reproduce from the printed geometry, and the text's "up to 50 %" viscous displacement reduction is 31 % and 41 % in its own Table 1.
- Kim and Kang 2017: a damper tuned for wind or for earthquake loses performance in the other hazard; text and Table 3 differ in the last digit of one value.
- Kamgar 2019 prints E = 20.4e8 N/m2 for a concrete building, about 2 GPa; recorded, not used.
- Semi-active MR damping, steel-plate walls and review percentages do not transfer to the passive FVD/BRB RC thesis model.

Ledger: `engineering/agent_edits/20261209_literature_L122_L129_outrigger_damper_upload.md`.
