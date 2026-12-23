# devices.py — FVD and BRB nonlinear mechanics and demand helpers

The harmonic Maxwell screen supplies the exact [Radau Jacobian](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html). With dimensionless force x, the signed dashpot rate has derivative |x|^(1/α−1)/α, equal to one for α = 1. Only the force column is nonzero. Work and heat are passive integrals. This avoids an overflow seen in finite-difference step selection. The OpenSees viscous material and history integrator are unchanged.

**Python source:** [components/sections/devices.py](../../../../components/sections/devices.py)
**Current Git blob SHA:** 25567223c27257a7ab0bd3382ef1021bbb571c96
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Implements Maxwell ViscousDamper with twoNodeLink (local axis 1, Rayleigh optional), Steel02 BRB core with corotTruss, and experimental-data-only response helpers. The new convert_fvd_cd_mm_to_m(Cd, alpha) returns Cd multiplied by 1000 raised to alpha. summarize_fvd_history returns peak relative force, velocity, displacement, travel and two signed work integrations. brb_cumulative_plastic_ductility requires an ACTUAL plastic deformation history and a separately established positive yield displacement.

## Explicit assumptions and known deficiencies
All parameters must be finite and unit consistent, with FVD K in force/length and Cd in force*(time/length)^alpha. The two signed work integrals are NOT labeled positive dissipated energy until recorder force/velocity sign conventions have been verified. Steel02 corotTruss does not by itself qualify a BRB under cyclic fatigue, fracture, connection eccentricity, casing or brace-core slip.

## Required thesis engineering changes
Validate a full FVD hysteresis curve with test K/Cd/alpha and connection rigidity; verify BRB hysteretic strength, tensile/compressive asymmetry, cumulative plastic ductility, local eccentricity and fatigue against experimental protocols. Add native unit tests for twoNodeLink axis, force sign and multi-step integration before using metrics in the M0–M6 suite.

## Cited scientific context
- R05 §3 and Eq. (5) describe the signed velocity law and Maxwell model. Table 4 gives the FVD coefficient units. The conversion from millimetres to metres follows from those units. [Korkmaz and Kircil](https://www.mdpi.com/2075-5309/16/4/711)
- R07 Eq. (5) defines cumulative ductility as hysteretic work divided by the product of yield force and yield displacement. This module's diagnostic instead sums absolute increments of isolated core plastic displacement and divides by yield displacement. Fatigue qualification needs independent experimental evidence. [Guerrero Bobadilla et al.](https://doi.org/10.1016/j.soildyn.2025.109700)
- R06 studies damper placement in a composite tower. R08 studies BRB connection eccentricity. Both are stage-specific context listed in the [research source register](../../../00_RESEARCH_REFERENCES.md).

## Required regression output
Unit/metadata tests, isolated material or wall benchmarks, complete solver log, model+record hashes, type-safe status, full-record duration and independent ETABS/experiment comparison. Avoid marking a case verified if any gate remains unresolved.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md) · [G00–G10 acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)


## 2026-12-02 addition
`brb_cumulative_ductility_from_hysteresis(force, displacement, Py, uy)` implements Guerrero Bobadilla et al. (2025) Eq. (5): trapezoid integral of P du divided by Py·uy (exact for piecewise-linear histories). It is a demand measure for comparison with a threshold such as the AISC 341 value of 200 quoted by Aguaguiña et al. (2019), not a fatigue-life prediction, and it is a different quantity from `brb_cumulative_plastic_ductility` (normalised plastic travel). Test: `tests/test_brb_cumulative_ductility_hysteresis.py` (hand value 12.5 for a ±5·uy elastic-perfectly-plastic path). Literature context: `LITERATURE/DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md`.


## 2026-12-03 addition
`fvd_card_from_literature("saxena2022")` returns K = 50000 kN/m, Cd = 8e6 kN s/m and alpha = 1 from the register (L058, Methodology FVD paragraph) as keyword arguments for `define_fvd_material`, tagged `TRANSFERRED_NOT_CALIBRATED`. Opt-in only: `define_fvd_material` still has no default K, Cd or alpha, and other papers are refused because none prints a complete set. Test: `tests/test_fvd_literature_card_20261203.py`.

## 2026-12-03 integration (L013, L055)
`brb_glp_turning_points` now reads the GLP-1/GLP-2 amplitudes and cycle counts from `brb_literature` (Table 4 of the data article, held once); the turning points are unchanged and the existing test passes as before. New: `brb_cpd_from_cycle_peaks` (Cao Eq. 8), `brb_cpd_threshold_status` (compares with the registered 200; status is always "COMPARISON ONLY; NOT PROJECT QUALIFICATION") and `brb_ylr_in_published_range` (0.40–0.70 of Table 1). Tests: `tests/test_brb_literature_20261203.py::Integration`.

## 2026-12-05 integration (L057)
`fvd_coefficient_vs_yang2021(Cd, alpha)` compares a damping coefficient in kN/(mm/s)^alpha with the 700 kN/(mm/s)^0.3 limit of Yang et al. (constraint (7), a product-availability limit in a wind-comfort optimisation of another mega-frame core-wall building) and returns the two optimised values 635 and 665 (Section 5 text and tables). The verdict `below_limit` is given only when the exponent equals the paper's 0.3 (`comparable`); otherwise None. Status string says "NOT A SEISMIC OR PROJECT LIMIT". Reads `yang.*`. Test: `tests/test_fvd_yang2021_l057_consumer_20261205.py`.

## 2026-12-05 integration (L092)
`fvd_stiffness_vs_akcelyan2018(Kd_kN_m, Ks_kN_m=None, alpha=None)` reports whether a damper-portion stiffness, a series (damper with support) stiffness and an exponent lie inside the tested envelope of Akcelyan et al. Table 1 (Kd 119-438 kN/mm, the 119 end marked estimated in the paper; Ks 60-179 kN/mm; alpha 0.38, all checked against the printed table). Stiffness in kN/m. The status string says tested envelope only, not a permissible range. Reads `akcelyan.*`. The docstring of `visual_materials.fvd` no longer attributes K = 300 kN/mm and alpha 0.30 to this paper (not printed in it). Test: `tests/test_fvd_akcelyan2018_l092_consumer_20261205.py`.

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L054: Mario Aguaguiña et al., *Loading protocols for qualification testing of BRBs considering global performance requirements*, doi:10.1016/j.engstruct.2019.03.094. Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.
