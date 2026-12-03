# tools/build_remaining_literature_list.py

Generates `LITERATURE/REMAINING_VERIFICATION_LIST.csv` and `.md` from `LITERATURE/MASTER_LITERATURE_INDEX.csv`.

- A paper is listed until its index note records a full read. Explicit `PRIMARY_READ_SCOPE`, `PRIMARY_READ_PARTIAL` and date-stamped equation-only access notes remain pending. Explicit full-read wording in `PDF_access_and_license` also counts; it does not establish redistribution rights. Legacy markers elsewhere are retained pending a structured evidence-state migration. The classifier lowercases the combined text once, not once per marker.
- `DOI_check` compares the index title with the Crossref title (cache `LITERATURE/.doi_check_cache.json`). Rows without a DOI are standards, manuals, software or reports. DOIs that Crossref does not hold but the publisher page prints are listed in `PUBLISHER_CONFIRMED`.
- Run `python tools/build_remaining_literature_list.py` (network) or add `--offline` to reuse the cache.
- A listed paper is not evidence of a wrong value; it only means the full text has not been read yet.

## 2026-12-03 — lossless pending-source projection

Stream the master CSV through a context-managed reader instead of retaining an extra list. Preserve the complete author, title and thesis-applicability fields; do not shorten bibliographic evidence, restrictions or caveats. Offline mode does not write the DOI metadata cache or access the network; empty DOI entries retain the explicit no-DOI status. Existing reading classifier, DOI checks, row order, source IDs and engineering evidence remain unchanged. Tests compare full fields and offline regeneration against both committed outputs. The pinned source projection found 103 master records and 73 pending, with 3 author, 7 title and 25 applicability fields truncated by the previous generator. No new paper reading, source-value validation or native analysis is claimed; Python CI pending.
