# 2026-12-05 L065 Popovics 1973: register consumer (strength-only stress-strain curve)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default changed.

Source: supplied PDF ecfc2c39-popovics1973.pdf (Cement and Concrete Research Vol. 3, pp. 583-599, 1973; page headers print Vol. 3, No. 5). Text read by pdftotext -layout: Eqs. 2, 3, 6, 9, 10, 13 located (n = 0.4e-3 f0 + 1.0, e0 = 2.7e-4 f0^(1/4) psi, E/Eo = n/(n-1) = 1 + 2500/f0). The index note "volume and pages from memory, verify" is resolved (Vol. 3, No. 5, 583-599 printed). The PDF copy does not print the DOI; the DOI in the index is not re-verified here.

Changed
- `components/sections/mander_confinement.py`: `popovics1973_stress`, `popovics1973_initial_modulus_ratio` (read popovics1973.*).
- `tests/test_popovics_1973_l065_consumer_20261205.py` (5): peak, hand value at 2 e0, E/Eo identity, agreement with `popovics_confined_stress`, keys read and validation.
- Guide section, index note, regenerated maps.

Status: new functions only; no existing output changed. Eq. 10 (E from f0) and Eq. 13/14 not registered. No NLTHA or native acceptance claimed.
