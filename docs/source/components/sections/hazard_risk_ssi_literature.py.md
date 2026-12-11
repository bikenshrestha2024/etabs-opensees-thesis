# hazard_risk_ssi_literature.py — source documentation

**Python source:** [components/sections/hazard_risk_ssi_literature.py](../../../../components/sections/hazard_risk_ssi_literature.py)
**Values:** `components/sections/verified_source_values.py` (keys `parajuli2021.*`, `ram2013.*`, `shen2022.*`, `basu2022.*`, `kubo2016.*`, `koketsu2024.*`, `varum2018.*`, `budak2022.*`, `odabasi2021.*`, `azzam2026.*`, `hasan2024.*`, `dorrinia2025.*`, `lyu2023.*`, `li2020.*`, `cantagallo2024.*`, `donaire2026.*`)
**Tests:** [tests/test_hazard_risk_ssi_literature_20261209.py](../../../../tests/test_hazard_risk_ssi_literature_20261209.py)

## What it does
Reference-only helpers for L130-L149 (20 papers, 2026-12-09). Only two (L139 Budak, L142 Azzam) plus L149 Koketsu were read beyond the abstract; the rest contribute numbers printed in abstracts or the passages named in the index row. Nothing here is an NBC 105:2025 value, a model default, a ground-motion selection or an engineering acceptance. Verdict gate: SOURCE_CHECKED.

| Area | Functions |
|---|---|
| Nepal hazard (L131, L133) | `parajuli2021_pga_range_g`, `parajuli2021_sa_max_g`, `ram2013_bedrock_pga_range_g` |
| Gorkha and Kathmandu basin (L130, L148, L149, L143) | `shen2022_basin_period_band_s`, `kubo2016_observed_period_band_s`, `moment_magnitude_from_m0_Nm`, `koketsu2024_m0_from_area_Nm`, `varum2018_collapsed_share` |
| Collapse risk (L139, L140) | `annual_rate_from_return_period`, `budak2022_margin_over_mce`, `odabasi2021_mean_below_tolerable` |
| Outrigger-soil (L142) | `azzam2026_drift_reduction`, `azzam2026_single_level_reductions` |

## Rules and caveats
- Azzam et al. is a static (equivalent static load, Fb = 0.0985 W) Plaxis study of a 20-storey building; it is not a dynamic validation of the thesis model.
- Budak: the abstract names 8e-5 incipient collapse while the conclusions give 8e-5 for partial collapse and 4e-5 for near collapse; stored as `DOCUMENTED_DISCREPANCY`.
- Gorkha source: Kubo (M0 7.5e20 N*m, Mw 7.9) and Koketsu (7.4e20 N*m, Mw 7.8) differ; both kept as printed.
- Hazard ranges (L131, L133) and the Kathmandu scenario (L149) are literature context; the thesis spectrum stays NBC 105:2025.
- Units: km, km2, km/s and g/cm3 are stored in canonical m, m2, m/s and kg/m3.
