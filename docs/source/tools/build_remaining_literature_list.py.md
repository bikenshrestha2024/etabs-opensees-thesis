# tools/build_remaining_literature_list.py

Generates `LITERATURE/REMAINING_VERIFICATION_LIST.csv` and `.md` from `LITERATURE/MASTER_LITERATURE_INDEX.csv`.

- A paper is listed until its index note carries a read marker (`PRIMARY_READ`, `READ_IN_FULL`, `read in full`).
- `DOI_check` compares the index title with the Crossref title (cache `LITERATURE/.doi_check_cache.json`). Rows without a DOI are standards, manuals, software or reports. DOIs that Crossref does not hold but the publisher page prints are listed in `PUBLISHER_CONFIRMED`.
- Run `python tools/build_remaining_literature_list.py` (network) or add `--offline` to reuse the cache.
- A listed paper is not evidence of a wrong value; it only means the full text has not been read yet.
