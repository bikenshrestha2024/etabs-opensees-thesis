# 2026-12-05 L057 Yang et al. 2021: register consumer (FVD coefficient comparison)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default changed.

Source: supplied PDF aa1eee4b-...-L057.pdf (Shock and Vibration 2021, doi 10.1155/2021/6673682). Re-checked in the text: conclusion (2) damping coefficient below 700 kN/(mm/s)^0.3, exponent 0.3, constraint (7) "Ci < 700", optimised coefficients 635 and 665 kN/(mm/s)^0.3 (text of the results and conclusions). Note devices.py cites the DOI as 10.1155/2021/6673682 and verified_source_values.py header does too (consistent).

Changed
- `components/sections/devices.py`: `fvd_coefficient_vs_yang2021` (reads yang.*, comparison only, no verdict for other exponents).
- `tests/test_fvd_yang2021_l057_consumer_20261205.py` (4).
- Guide section, index note, regenerated maps.

Status: new function only. The 700 limit is a wind-comfort product-availability constraint for another building, not a seismic or project limit; `select_fvd_response_candidates` still only cites the paper in its docstring (it checks stated user limits). No NLTHA or native acceptance claimed.
