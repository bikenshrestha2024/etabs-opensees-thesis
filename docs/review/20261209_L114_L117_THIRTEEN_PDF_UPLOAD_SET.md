# 13-PDF upload set: integration record (2026-12-09)

Status: SOFTWARE_ONLY, documentation and index only. Nothing here is an engineering acceptance, a native ETABS or OpenSees run, or a change to a model value. Literature values are not registered in code by this note.

## Upload set

| Upload | Index ID | Outcome |
|---|---|---|
| s10518-019-00570-y (Gunes and Ulucan 2019) | L114 (new) | Read in full as text. |
| s10518-017-0233-4 (Altieri et al. 2018) | L115 (new) | Read in full as text. |
| s11803-014-0231-3 (Tan et al. 2014) | L116 (new) | Read in full as text. |
| s10518-026-02595-6 (Li et al. 2026) | L117 (new) | Read in full as text. |
| Lin et al. 2018 (eqe.3072) | L056 | Second copy, different hash from the 2026-12-03 copy; DOI and page count match; body not re-read. |
| Smith and Willford 2007 (tal.413) | L001 | Second copy, different hash; DOI and page count match; body not re-read. |
| s42107-022-00507-y (Saxena et al.) | L058 | Second copy, different hash; DOI and page count match; body not re-read. |
| s10518-019-00658-5 (Kolozvari et al.) | L094 | Second copy, different hash; DOI and page count match; body not re-read. |
| s10518-026-02428-6 (Ozkaya et al.) | L011 | Same SHA-256 as the recorded copy; no change. |
| s10518-026-02696-2 (Akalp et al.), s10518-025-02148-3 (Tura et al.), Carreno et al. 2019, NIST TN 2254 | L002, L097, L091, L100 | Already recorded earlier today; hashes unchanged. |

Figures in the four new papers were read through captions and extracted labels, not looked at. DOI, title, authors, volume, pages and online date of L114-L117 were checked against Crossref.

## What the four new papers add

- **L114 (near-fault, Tp/T1).** The ratio of pulse period to first-mode period decides where the demand falls. Tp/T1 below 1 raises higher-mode demand at upper storeys; above 1 gives first-mode demand and the largest drift. Records were rotated to the maximum pseudo-velocity direction and scaled over 0.2T1 to 1.5T1. For the thesis it is a record-selection and reporting pattern only: the building has no outriggers or dampers and the stiffness modifiers follow the Turkish code.
- **L115 (FVD exponent).** Lower exponents cut the summed damper force for the same drift target; a variable storey distribution cut it further; a single-hazard-level design underestimated the damper constants. It supports treating the exponent and the storey distribution as design variables. The numbers come from a 3-storey steel frame with synthetic motions.
- **L116 (damped outrigger, analytical).** Damper in series with the column axial stiffness acts as a rotational spring; optimal first-mode position about 0.51L for a damped outrigger against 0.55L for a stiff one; core-to-column stiffness ratio p should stay at or below 4 for 5% added damping. A linear single-outrigger check, not a design value.
- **L117 (TVMD outrigger).** An elastic-core 60-storey benchmark. A plain viscous-damper outrigger gave no displacement gain over a stiff outrigger (0.372 m against 0.366 m median) but lowered top-floor acceleration by 14.1%; the tuned designs differ by mode. The paper's own text and tables disagree slightly (spring stiffness, mass ratio), so no value is taken from it.

## Limits

None of these papers analyses an asymmetric RC building with FVDs and BRBs under NBC 105:2025. Each is tagged NOT_PARAMETER_TRANSFER. Any use of a number from them in a model needs the literature-values-nltha skill and the canonical rules first. The four second copies were not compared page by page with the first copies; only DOI, page count and hash were checked.
