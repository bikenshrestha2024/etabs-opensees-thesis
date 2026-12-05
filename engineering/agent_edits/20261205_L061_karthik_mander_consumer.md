# 2026-12-05 L061 Karthik and Mander 2011: register consumer (Table 1 comparison set)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default changed.

Source: supplied PDF 30b58e84-karthik2011.pdf (4 pages, J. Struct. Eng. 137(2) 270-273, DOI printed on page 1). Full text read by pdftotext -layout (Eqs. 1-6, Table 1, Fig. 1); the index row had said "publisher abstract only", corrected. Table 1 values (eps_co, f't, eps_cc, eps_c1, f_c1, eps_cu, f_cu) verified against the printed table, p. 271.

Changed
- `components/sections/mander_confinement.py`: new `karthik_mander_core_parameters` reading karthik2011.* (comparison set, not wired into any default).
- `tests/test_karthik_mander_2011_l061_consumer_20261205.py` (5): hand values, equality with the register accessors, keys read, input validation, default path does not use it.
- Guide section, index row corrected, regenerated maps.

Status: new function only, no existing output touched. Not applied to the project columns; the paper's Eqs. 1-3 stress-strain curve and the stress-block parameters (Eqs. 6-) are not implemented (the stress-block equations are hand-check tools for a different task). Keys karthik2011 eps_c1 and fc1 are read only for K = 1. No NLTHA or native acceptance claimed.
