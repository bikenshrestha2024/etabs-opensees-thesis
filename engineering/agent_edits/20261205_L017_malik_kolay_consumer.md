# 2026-12-05 L017 Malik and Kolay 2023: register consumers (optimum-range comparison)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default changed.

Source: supplied PDF 21b26268-...-L017.pdf (27 pages, doi 10.1002/tal.2003). Registered ranges re-checked in the text of Section 6 and conclusion 3 (eta 0.6-0.9, chi1 0.2-0.5, p 0.1-0.4; conventional eta 0.65-1.0); Section 2.2 Kd = 10 Kc. Prototype is a 60-storey, 210 m core-outrigger building (stated so in the docstring). Seismic-only chi1 0.1-0.3 and wind-only ranges are printed but not registered.

Changed
- `components/sections/damped_outrigger_literature.py`: `malik2023_optimal_ranges`, `malik2023_check_parameters`, `malik2023_series_delta` (read malik2023.*; the Eq. 1-5 functions untouched).
- `tests/test_malik_kolay_2023_l017_consumer_20261205.py` (5).
- Guide section, index note, regenerated maps.

Status: new functions only; no existing output changed. The check is guidance for the paper's own prototype, not a design limit for this thesis building. No NLTHA or native acceptance claimed.
