# L150-L163: second upload set (2026-12-09)

Status: SOURCE_CHECKED only. SOFTWARE_ONLY on Linux; no ETABS or OpenSees run; no model default changed.

## Identity
19 files uploaded: 5 byte-identical to earlier uploads (L143, L145-L148; repeat notes added), 14 new (L150-L163). All 14 DOIs confirmed on Crossref.

## Reading depth
| Depth | Papers |
|---|---|
| PARTLY READ | L150 Sun, L157 Gremer, L158 De Domenico, L159 Kiral |
| NOT READ beyond abstract and quoted passages | L151-L156, L160-L163 |
No paper is read in full.

## Relevance to completing the NLTHA
- Most useful: L150 (OpenSees validation with a Rayleigh recommendation), L151 (error levels a macro model shows against the same test), L153 and L152 (MVLEM-3D and slab effects), L155 (bar fracture model), L157 (anchor mode choice).
- Still needs the full text before any parameter is adopted: L150 damping details, L155 calibration table, L153 slab parameters.
- None of them overrides an existing single-source card.

## Discrepancies recorded
Damper alpha range (L158 vs L159). L150 recommends tangent-stiffness (transient) Rayleigh damping. Checked in code: `apply_structural_rayleigh` in `components/nonlinear_time_history/damping_regions.py` applies the committed-stiffness form (4th `rayleigh` argument, betaKcomm) to structural elements only, so the repo setting is already of the recommended kind. Not run natively here; the ratios the native model actually produces remain to be confirmed.
