# literature_parameter_sets.py

Typed, opt-in accessors over the verified register so every read paper's data has a code consumer.

- `family(prefix)`: all register values under a prefix, canonical units.
- `cao2024_brb_calibration()`, `guerrero2025_brb_steel02()`, `korkmaz2026_fvd_catalog()`, `lin2018_example()`, `smith2007_example()`, `saxena2022_device_parameters()`.

Nothing here changes the building model, its defaults or its cards; a caller must opt in. Solver use of these values is comparison or benchmark data, not engineering acceptance.
Tests: `tests/test_literature_parameter_sets_20261203.py` (every register family reachable; Cao K = Fy/dy within 1-2 %; Guerrero Py = K uy; Lin example reproduces Table 4 UM periods within 2 %).

Register status: `LITERATURE/Components/VERIFIED_SOURCE_VALUES.csv` now reports `RUNTIME_CONSUMED` for keys observed read by production modules (`tools/build_register_consumer_map.py` writes `REGISTER_RUNTIME_CONSUMERS.json`), `MATCH`, `BY_CONSTRUCTION` or `DIFFERS_DOCUMENTED`. The Kolozvari 2018 RW-A15-P10-S78 geometry and f'c are cross-checked against `definitions.WALL_REFERENCE_PROFILE`; the differences are the paper's rounding of inch values to SI.

- `attard1996_peak_compressive_strain(fc_mpa, ec_mpa, aggregate)`: L070 Eqs. 9–10, returns positive uniaxial peak strain for explicit crushed or gravel aggregate. Reference-only, no automatic concrete card transfer. Valid model strength 20–130 MPa; experiments 60–130 MPa. Existing register coefficients are the sole numeric source. Table 3 mix eH and invalid inputs covered by the regression test.

## 2026-12-05 second intake

- `lin2023_friction_yield_force(normal_force_kn)`: L025, two-surface slip force in kN from the registered friction coefficient; no FVD transfer.
- `ozkaya2026_reference_comparison(configuration)`: L011 CSS and ESS1–ESS7; roof displacement in m, drift fraction, base shear in kN, and recomputed reductions from printed absolute values.
- `rezapour2026_frequency_comparison(case)`: L015 SSW/ASW, source macro/micro frequency comparison in Hz by reported mode index, not verified mode-shape matching.

All are opt-in comparisons; no project material card changed. Tests use published examples and invalid-input cases.

## 2026-12-05 third intake

- `zhou2013_reference_comparison(case)`: L024 Tables 7–8, four exact case labels p035, p100, p220, p400; mean base shear in kN, PGA in g, ratios dimensionless, derived positive reduction, missing extra damping as None.
- `zhou2013_reference_periods()`: L024 Table 1, three paired periods in seconds; not mode-shape verification.

See [third intake reconciliation](../../../../LITERATURE/20261205_MARKDOWN_INTAKE_BATCH3.md). No project defaults changed.

## Fourth intake (2026-12-05)

`bilgin2024_confinement_case(frame, variant)` retrieves published pushover inputs and independently recomputes roof target displacement. `is1786_reference_coupon_screen(grade, fy_mpa, fu_mpa, fracture_elongation)` checks three base-edition criteria only; elongation is a ratio at fracture, not uniform strain. `is13920_2016_wall_stress_screen(fck_cube_mpa, edge_compression_mpa, thickness_m, factored_shear_stress_mpa)` screens selected stress and two-curtain triggers without assigning wall regions, considering full boundary history or approving NBC compliance. All return explicit non-approval. L062 and L064 inputs remain accessible with `family`.

## Amended seismic reinforcement reference screen

`is13920_2016_seismic_steel_screen(nominal_grade_mpa, proof_stress_mpa, ultimate_stress_mpa, elongation)` checks permitted grades, minimum elongation, inclusive ultimate/proof ratio and actual proof stress consistency. Units MPa and dimensionless elongation. IS 1786 conformity and project calibration remain NOT_ASSESSED. No existing L077 behavior or project material defaults changed.

## Original L011 follow-up

The 31-page exact-hash PDF was read and its 13 figures inspected qualitatively. The source FNA assumes an elastic primary system; a single EW record was applied along both axes. The independent direct-integration comparison is an ESS6-only 6.29 s seismic window following a 5 s gravity ramp, not full-record validation. Table 9 absolute-response targets remain the comparator inputs; do not infer synchronized energy balance from the separate maxima in Table 8. See [full inventory review](../../../../LITERATURE/20261205_FULL_INVENTORY_REVIEW.md). Existing numerical API and default model inputs unchanged.

## Merge with the branch full-read keys (2026-12-06)

The accessors above now read the canonical full-read keys of the same papers (`ozkaya2026.table9/table5.*`, `rezapour2026.table6.*`, `zhou2013.table1/table7/table8.*`, `bilgin2024.case*`, `is1786_2008.t3.*`, `is13920_2016.cl*` and `amd2.cl5_3_1.*` (L078, same edition as L104), `lin2023.model.Cf`) through the private `_pick(map)` helper; their return values and labels are unchanged. `ozkaya2026_device()` (L011 Table 6) and `zhou2013_device()` (L024 Sec. 2.1) replace `family("ozkaya2026.device")` / `family("zhou2013.device")` in `33_COMPARE_OUTRIGGERS.py`, with the same labels; damper coefficients in `kN/(m/s)^a`. L062 inputs are `heo2008.model.*`/`frame.*`; L064 inputs are `pham2026.model.*`. Key map: `engineering/agent_edits/20261206_MERGE_origin_main_reconciliation.md`.
