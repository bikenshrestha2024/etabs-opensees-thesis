# Edit evidence: fourth upload batch, BRB values (2026-12-09)

- Model: UNKNOWN (not observed). Preflight acknowledged (32 supports + 44 shear-wall mesh points; 1.0D+1.0L gravity separate from NBC 105:2025 Table 5-1 seismic weight; source EDB untouched).
- Status: SOURCE_CHECKED only; no native run; no model default changed.

## Findings
- 13 of the 20 PDFs match indexed files by SHA-256 (L042, L051, L118-L120, L122-L129); L051 is a pushover paper and L122 a CFD paper, no NLTHA component values there.
- 7 were not indexed: added L165-L171 (DOIs checked on Crossref). Three are BRB papers (L165-L167); four are torsion or asymmetric-pushover papers with no component values (abstract-level only).

## Changes
- `verified_source_values.py` Task 21: 16 keys (`lin2019.*`, `catalan2025.*`, `ghowsi2019.*`) and one DOCUMENTED_DISCREPANCY (L167 2 % Rayleigh vs repo 2.5 %).
- `modelling_validation_literature.py`: `brb_core_strain` (L166 Eq. 1), `brb_min_yield_length_ratio` (its inversion), `brb_series_stiffness`.
- `tests/test_batch4_brb_values_20261209.py` (written first; 9 failed, then pass).
- Index rows L165-L171; registers, code map, remaining-literature list regenerated.

## Limits
Equations read from extracted PDF text. L166 uses IDARC/Bouc-Wen and L165 ABAQUS, so only geometry and ratio relations transfer to the OpenSees Steel02/corotTruss BRB. No thesis yield-length ratio is stated: it needs the native drift demand and brace angle.
