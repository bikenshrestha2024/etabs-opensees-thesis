# verify_original_matched_pairs.py

The verifier reads PEER `.AT2` headers and samples, checks each original against the original source register, and joins it with the matched file and pair audit. Its callable `verify_original_matched` returns audit data and can check a proposed output path against both registers and their waveform paths. The CLI uses exclusive creation of each JSON report so repeated runs preserve prior files.

The root launcher, `python -m tools.verify_original_matched_pairs`, and the historical direct script use the same command options. The program guide documents exit statuses, acceleration units, metadata and the limits of the evidence. [Program guide](../../programs/36_GROUND_MOTION_PROVENANCE.md) · [Verifier implementation](../../../tools/verify_original_matched_pairs.py)

## 2026-12-06 — unambiguous lineage register snapshot

The original register requires unique headings, all required columns, complete rows, sixteen distinct component filenames (case-insensitive) and portable basename-only filenames. The matched register is parsed once with the existing matched verifier's validation and those same rows are used for lineage, protected output paths and matched waveform evaluation. A malformed CSV is rejected before report publication. Existing event/component join, numerical sample calculations, source hashes, units, tolerances and status semantics are unchanged. This reduces register reads from two to one; no full-waveform runtime improvement is measured. It is not an atomic filesystem snapshot or a guarantee against concurrent mutation of waveform files. Original and matched private waveform bytes and matching session logs still require independent review. Regression: `tests/verify_original_matched_pairs.py`.
