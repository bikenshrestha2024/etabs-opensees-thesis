# Eight-PDF upload set and paper digests

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. SOFTWARE_ONLY.
- `LITERATURE/MASTER_LITERATURE_INDEX.csv`: new rows L175 to L178; notes with SHA-256 on L018, L021, L023, L020.
- New `LITERATURE/PAPER_DIGESTS/` (README, seven digests, INDEX.csv/json), `tools/build_paper_digest_index.py`, test, guide, review note `docs/review/20261211_EIGHT_PDF_UPLOAD_SET.md`.
- Elsevier list priority rule: BACKGROUND_ONLY rows are no longer HIGH just for being uncited. Regenerated remaining list (79 rows), code map, Elsevier list.
- No code, model value or solver setting changed. No paper was read in full.

## Follow-up corrections (same day)
- L173 was read further (Sections 1 to 7, opening of 8, conclusions) and now has a digest; the erratum L174 has a digest. Read statuses stay NOT_READ_IN_FULL for L173.
- Value spot-check of the second copies: 15 of 18 stored kolozvari2023 numbers are in the new L007 copy, 18 of 20 kolozvari2021 numbers in the new L047 copy; the misses are unit or percent forms. Recorded on the L007 and L047 rows.
- Earlier claim withdrawn: the constant -215 kN vertical value at the storey-3 and cap-truss nodes is the applied nodal gravity load that `nodeUnbalance` returns (the same nodes show -10.75 kN = 0.05 x 215 at an accepted gravity step), not a convergence residual. See the correction in `docs/validation/20261211_BASELINE_FAILED_STEP_LOCALISATION.md`.

## Second follow-up
- Six supplied papers (L018, L021, L023, L176, L177, L178) carry a publisher notice reserving text and data mining and AI training rights. Their digests were cut back to metadata and a topic pointer; L175 (CC BY-NC) got a fuller digest after Sections 1 to 4.2 were read. L018 Sections 1 to 5 were read in the session but not summarised in the repo.
- No paper was read to the last page; statuses stay NOT_READ_IN_FULL.
