# tools/build_remaining_literature_list.py

Generates `LITERATURE/REMAINING_VERIFICATION_LIST.csv` and `.md` from `LITERATURE/MASTER_LITERATURE_INDEX.csv`.

- Set `PDF_inventory` to `Alias of L078` (with the appropriate source ID) for a historical ID that points to a canonical work. When the canonical row exists, its entry tracks the reading status. Unresolved aliases remain visible for review.

- A paper is listed until its index note records full-text wording or an inherited reading marker. Explicit `PRIMARY_READ_SCOPE`, `PRIMARY_READ_PARTIAL` and date-stamped equation-only access notes remain pending. Explicit full-read wording in `PDF_access_and_license` also counts; it does not establish redistribution rights. Legacy markers elsewhere are retained pending a structured evidence-state migration. The classifier lowercases the combined text once and uses precompiled evidence patterns.
- `DOI_check` compares the index title with the Crossref title (cache `LITERATURE/.doi_check_cache.json`). Rows without a DOI are standards, manuals, software or reports. DOIs that Crossref does not hold but the publisher page prints are listed in `PUBLISHER_CONFIRMED`.
- Run `python tools/build_remaining_literature_list.py` (network) or add `--offline` to reuse the cache.
- A listed paper is not evidence of a wrong value; it only means the full text has not been read yet.

## 2026-12-03 — lossless pending-source projection

Stream the master CSV through a context-managed reader instead of retaining an extra list. Preserve the complete author, title and thesis-applicability fields; do not shorten bibliographic evidence, restrictions or caveats. Offline mode does not write the DOI metadata cache or access the network; empty DOI entries retain the explicit no-DOI status. Existing reading classifier, DOI checks, row order, source IDs and engineering evidence remain unchanged. Tests compare full fields and offline regeneration against both committed outputs. The pinned source projection found 103 master records and 73 pending, with 3 author, 7 title and 25 applicability fields truncated by the previous generator. No new paper reading, source-value validation or native analysis is claimed; Python CI pending.

## 2026-12-03 — reading evidence quality

Distinguish explicit prose full-read wording from inherited tokens. A table/equation locator alone is not a full-text assertion; known immediate negation prefixes in all catalog fields do not qualify. Explicit partial/scope and dated equation-only notes continue to take precedence. The new `recorded_reading_evidence` API provides four states and `is_read` retains compatible pending-list membership for recorded markers. No new PDF read or adoption decision. A pinned independent JavaScript projection of the 103 rows found 21 explicit prose records, nine records with inherited/structured markers, and 73 pending (zero membership changes); actual Python regression and offline output freshness CI pending. L095 is an explicit structured READ_IN_FULL token, not merely a claim of partial review. The other eight marker-only records require evidence-quality follow-up, especially when publisher access notes describe a more limited retrieval. Keep historical evidence intact and do not equate the 30 excluded rows with 30 independently verified papers. This conservative pattern rule is not a general natural-language interpreter. Evidence: `engineering/agent_edits/2026-12-03/reading-evidence-classifier.json`.

## 2026-12-05 — current-main reconciliation

PR #401's source and regression changes are preserved with exact Git blobs. On pinned main `c439db8c3e497e031baaa7d4b254c171232fb824`, a Python replay of the transcribed classification logic passed 36/36 fixtures (baseline 14/36). An independent JavaScript projection of all 105 current index rows preserved the 60 pending IDs and their order exactly: 25 recorded prose full-text assertions, 20 recorded legacy or structured markers, 55 pending without full-read evidence, five pending scope-only. This is recorded evidence, not independent PDF reading, scientific validation or a new literature-value adoption. Full Python CI remains pending at creation. Only the generated Markdown explanation changes; CSV membership stays unchanged.
