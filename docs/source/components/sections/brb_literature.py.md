# brb_literature.py — source documentation

**Python source:** [components/sections/brb_literature.py](../../../../components/sections/brb_literature.py)
**Tests:** [tests/test_brb_literature_20261203.py](../../../../tests/test_brb_literature_20261203.py)
**Values:** `cao2024.*`, `aguaguina2020.*` and `peer2015_12.*` in [verified_source_values.py](verified_source_values.py.md)

## What it does
Relations and data from two BRB papers, in kN, mm and MPa. [REF L013 Cao et al. 2024, DOI 10.1007/s11803-024-2282-4] [REF L055 Aguaguiña et al. 2020, DOI 10.1016/j.dib.2019.104803]

| Function | Source | Check |
|---|---|---|
| `cao2024_initial_stiffness`, `_segment_stiffness`, `_transition_area` | Eqs. 1–3 | series sum 1/Ky + 2/Kt + 2/Kc (confirmed on the page image) |
| `cao2024_yield_force`, `_yield_displacement`, `_restrainer_buckling_load` | Eqs. 4–7 | printed Fy/K gives 2.20 mm; BRB0 2.107 against 2.10 |
| `cao2024_cpd`, `_equivalent_damping` | Eqs. 8–9 | Eq. 8 is Σ[2(\|Δt\|+\|Δc\|)/Δy − 4] |
| `aguaguina2020_protocol`, `_cpd` | Tables 3–4 | CPD and μmax for the US, EU, CN, JP and CA histories reproduce Table 5 within rounding (1D: 566/742/604/535/130 against 565/741/603/534/130) |
| `AGUAGUINA2020_TABLE2`, `aguaguina2020_specimen` | Table 2 | 35 rows; Fysc·Asc = Pysc within 1 % and εy·Ly = Dby within 1.5 % for every row |

## Observations about the papers
- Cao Table 3 prints the CPD difference as −13.8 %. That is BRB0 relative to BRB30 (371/326 − 1 = +13.8 %); BRB30 relative to BRB0 is −12.1 %. The text says "13 % higher", consistent with the first reading.
- BRB30's printed yield displacement 2.39 mm differs from 146/60.06 = 2.43 mm by 1.7 %; both are recorded.
- The Cao core cross-section is not printed in the text; the area implied by Fy/σy is about 600 mm².

## Not coded
Aguaguiña Tables 1, 5 and 6 are simulation databases (BRBF campaigns and per-specimen results); only the YLR range from Table 1 is registered. The Cao ABAQUS contact and mesh settings are in the register where they are numbers; Figures (hysteresis, strain, buckling) are not transcribed.

## Limits
These are laboratory specimens and a literature database, not calibration of this project's braces. A transfer to M0–M6 needs the project's own brace data.
