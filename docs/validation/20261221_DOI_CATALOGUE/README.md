# DOI catalogue — register entries for cited DOIs (2026-12-21)

**Scope.** Every DOI cited in the repository is now in `LITERATURE/MASTER_LITERATURE_INDEX.csv`
(`LITERATURE/UNCATALOGUED_DOIS.csv`: 88 → 0). Step 1 (scanner normalisation, 88 → 76) is recorded in
`engineering/agent_edits/2026-12-21/doi-catalogue-scanner-normalisation.json`. This step adds the rest.

**What changed**

| Change | Rows |
|---|---|
| New register rows, sorted by DOI | L205–L279 (75) |
| Empty DOI field filled on an existing row | L181 → 10.14359/9633 |
| Wrong DOI in a document corrected | 10.31224/700110 → 10.31224/7001 (`docs/validation/20261216_COUPLING_TRUSS_RECORDER_REPLAY.md`; L274) |
| Remaining-verification list | 105 → 180 rows; Crossref title check re-run with pacing |
| NLTHA source key `Liu et al. 2022` | CITED_NOT_INDEXED → L210 |

**How each DOI was checked.** Title, authors, journal, volume(issue), pages, type and date were taken from the
registry record (Crossref `api.crossref.org/works/{doi}`; DataCite `api.datacite.org/dois/{doi}` for 4 dataset or
thesis DOIs) on 2026-12-21. Each record was compared with the text that cites it (first author, year, title words).
70 matched automatically; 5 partial matches were checked by hand and are consistent; 1 DOI was a typo.
The table is `DOI_VERIFICATION.csv` (opens in Excel; one row per DOI, with the check results and notes).

**What this does not claim.** None of the 75 new papers is marked read: each has
`PDF_inventory = "Full reading pending."` and `Thesis_relevance = "REFERENCE_ONLY | …"`. No value from them is
used in a model. A registry match confirms the citation, not the content.

**Open item.** L185 (10.7764/RDLC.19.3.224, existing row) is found in neither Crossref nor DataCite (HTTP 404 on
both, 2026-12-21). It needs a check against the journal's own page (Revista de la Construcción).

**Rules followed.** `engineering/rules/LITERATURE_VALUES_AND_NLTHA.md` (DOI check against registry: title, first
author, year; no paper marked read without reading).
