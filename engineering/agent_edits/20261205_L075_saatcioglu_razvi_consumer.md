# 2026-12-05 L075 Saatcioglu and Razvi 1992: register consumer (envelope comparison function)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model default changed.

Source: supplied PDF 6c68a0c1-saatcioglu1992.pdf (20 pages; title page prints Murat Saatcioglu and Salim R. Razvi, J. Struct. Eng. Vol. 118, No. 6, June 1992, pp. 1590-1607). Text read by pdftotext -layout; Eqs. 4, 5, 12-14 and Fig. 7 located; Eqs. 12-13 checked on the page image p. 1601. The index row had "authors not shown, unverified; date not read; abstract snippet", corrected from the PDF.

Changed
- `components/sections/mander_confinement.py`: `saatcioglu_razvi_envelope` (reads saatcioglu1992.* and `saatcioglu1992_fcc`).
- `tests/test_saatcioglu_razvi_1992_l075_consumer_20261205.py` (5): hand values, eps85, input rejection, register equality and keys read, column residual default unchanged.
- Guide section, index row (authors, date, access note), regenerated maps.

Status: new function only. Not wired into the column core model; swapping the Scott residual for 0.2 f'cc would change behaviour and mix papers, so it is not done. Rectangular-section f_le (k2 reduction, Eq. 6 onward) is not implemented; the caller supplies f_le. No NLTHA or native acceptance claimed.
