# Verified P28 section comparison

[Source](../../../../components/nbc105/p28_detail_report.py) · [Study and limitations](../../../validation/P28_DETAIL.md) · [Tests](../../../../tests/test_p28_detail.py)

The CLI accepts a study root and optional stop path. Validate the pinned linear and joint receipts before reading forces. Each build uses a fresh folder. Link verified tables to model and design hashes. Cross-check completed motion, solver input and reinforcement digests between three readers. Sealing an output establishes provenance only. Pages retain the snapshot time even as new motions arrive.

Use the shared P28 panel in the main GUI or either Studio. The solver route uses OpenSeesPy only. Results are a research comparison. No time histories run and no source model is changed.
