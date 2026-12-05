# 2026-12-05 L095 Chen and Moehle 2024: REFERENCE_ONLY record (no consumer added)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. Documentation and a test only.

Source: supplied PDF a1512c3a-2024-outrigger-action-...pdf (9 pages, ACI Struct. J. 121(2), Title No. 121-S24). Re-checked: Eq. 2 be = 2 c1 + l1/3, Eq. 3 beta = 4 c1/l1 with lower limit 1/3 (1/2 post-tensioned, Kang and Wallace 2005), worked example 164 in (printed SI form 4.27 m is inconsistent: 164 in = 4.17 m, recorded as a documented discrepancy), Table A1 lower-story b/l2 0.40 (column) and 0.88 (wall) in Appendix A. All six registered values match.

Changed
- `docs/source/components/validation/reference_library.py.md`: REFERENCE_ONLY record with the reason (equivalent-frame slab-beam model for post-tensioned flat plate calibrated on one test; the thesis building has no model path that replaces a slab by an effective-width beam) and the documented difference between Table A1 (0.40) and Eq. 2 (0.47).
- `tests/test_chen_moehle_2024_l095_reference_only_20261205.py` (4): values pinned, the paper's worked example, no production module reads the keys (fails if one appears so the record is revisited), guide and index state REFERENCE_ONLY.
- Index note, regenerated maps.

Status: REFERENCE_ONLY. No code or default changed; no consumer invented. No NLTHA or native acceptance claimed.
