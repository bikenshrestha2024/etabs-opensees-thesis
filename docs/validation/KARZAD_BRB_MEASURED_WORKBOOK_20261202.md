# Karzad BRB experimental workbook — actual source audit, 2026-12-02

**Evidence level:** measured-source audited, published FE comparison executed; no fresh native OpenSees reproduction, independent specimen fit or project qualification. This is an additive record, preserving earlier FVD/BRB and ETABS workbook audits. No raw workbook, private model or ground motions uploaded.

## Bibliographic and byte provenance

Abdul Saboor Karzad, Zaid A. Al-Sadoon, Abdullah Sagheer and Mohammad AlHamaydeh (2022), *Experimental and Nonlinear Finite Element Analysis Data for an Innovative Buckling Restrained Bracing System to Rehabilitate Seismically Deficient Structures*, Data 7(12), 171, DOI [10.3390/data7120171](https://doi.org/10.3390/data7120171). Dataset DOI [10.5281/zenodo.6795612](https://doi.org/10.5281/zenodo.6795612), CC BY 4.0. The workbook was provided directly by the researcher in this chat; its byte identity is verified against the local intake, not independently against Zenodo's published checksum.

| Source | SHA-256 | Pages |
|---|---|---:|
| BRB Data.xlsx | b7941fcf881fa9b851a9bfe29eddd1a8ed5a13aabfe62a0bd8b7bc96998adbd7 | — |
| data-07-00171-v3.pdf | ba46c287caeb279032bf2f12ac6cb1de4e9570c698376c87ece91e0d04fa07a9 | 12 |
| s10518-026-02428-6 (1).pdf | 461f330c7fb975c5328f032de1170eed022e72fd639fe0ee8279317b119ac0c0 | 31 |
| Optimal-parameters-for-tall-buildings-with-a-single-viscously-damped-outrigger-considering.pdf | 56f072c9f2f53ef4870d8030cfc5124d4f5dd586c7b9dc5d7d4edb8767eb7bc2 | 27 |

## 1. Full-cell inventory and execution

Read-only openpyxl scan of formulas and cached values, every sheet and populated cell; no modification or recalculation of source. Run locally:

    python tools/audit_karzad_brb_workbook.py "BRB Data.xlsx" > BRB_Data_Audit.json

Actual execution: 9/9 worksheets, 345303 populated cells, 43049 formulas, zero uncached formulas or cached Excel error values; source hash unchanged. Source data and derived results remain local. The formula audit verifies all cached energy cross terms; other spreadsheet formulas are inventoried, not claimed independently recalculated.

| Sheet | Populated | Formulas |
|---|---:|---:|
| Restraining unit details | 25 | 0 |
| Core bar details | 45 | 0 |
| Hysteresis Threaded (Th) | 77648 | 0 |
| Hysteresis Smooth Shaved (Sh) | 70832 | 0 |
| Hysteresis Threaded Notch Th-Nd | 23428 | 0 |
| Stiffness | 257 | 48 |
| Energy Dissipation | 171997 | 43001 |
| FE model results Threaded (TH) | 934 | 0 |
| Modeling properties | 137 | 0 |

## 2. Actual measured actuator histories

Source paper pp.2,6: Instron actuator, nominal 0.25 mm/s displacement-controlled tests. Six fabricated specimens are described, but the supplied workbook has three measured history tabs, one per core type, not six independently identified histories. No duplicate-specimen split is claimed.

| Type | Samples | Min/max force kN | Min/max stroke mm | Timestamp reversals | Raw signed work kNm | Timestamp-sorted signed work kNm |
|---|---:|---|---|---:|---:|---:|
| Th | 19411 | -79.8741 / 64.7862 | -32.0115 / 32.0056 | 827 | 53.068437 | 53.068968 |
| Sh | 17707 | -73.9224 / 44.6833 | -26.9694 / 27.0399 | 215 | 38.996421 | 38.996487 |
| Th-Nd | 5856 | -53.8121 / 40.7232 | -24.0069 / 24.0143 | 0 | 10.581258 | 10.581258 |

Total 42974 finite measured samples, all timestamps distinct within each history, no duplicate complete rows. One backward cycle-label transition in the original Th order; none after timestamp sorting. Sorting is a separate diagnostic, not a source rewrite or approved chronology correction. First measured stroke is nonzero for every type, so virgin-zero initialization cannot be asserted from the data. All three final histories are not closed cycles. Integrals are signed actuator work over available sample path, not automatically plastic dissipation.

The three copied data blocks in Energy Dissipation exactly match their measured source rows (cycle, stroke, load), all 42974 records. Cached cross product D/J/P = u_previous*F_current - u_current*F_previous, max absolute discrepancies 2.274e-13, 1.137e-13, 5.685e-14 kN.mm. Cross products require signed half-area treatment and endpoint closure for a polygon loop. Workbook's separately summarized group energy totals (T18/V18/X18) are 12412.3, 9759.9 and 4017 kN.mm. These are not the raw full-history signed work above; paper p.4 describes normalization by number of cycles. Never compare these two differently defined energy aggregates as though identical.

## 3. Geometry and constitutive distinctions

Paper p.2 and Fig.1 p.3: total core length 1320 mm; middle reduced segment 660 mm. Workbook rows 5–7: Th 79/79 mm2 (transition/yield), Th-Nd 79/49 mm2, Sh 50/113 mm2. **Sh workbook areas are reversed relative to paper's Fig.1/text (transition 113, reduced 50 mm2).** Preserve raw values and flag; no silent reassignment. Coupon values Th and Th-Nd Fy=585 MPa, E=180 GPa; Sh Fy=575 MPa, E=175 GPa. These are stainless-steel specimen values, not project Fe500/SHS values. FE Modeling properties tab separately lists core E=200 GPa, initial true plastic stress 758.1344925 MPa; paper p.8 uses combined hardening C1=6.5 GPa and gamma1=90. Do not substitute these ABAQUS plasticity parameters for Steel02 b/a1–a4.

Elastic coupon-based two-zone series stiffness (660 mm each; no connection flexibility): Th 10.7727, Th-Nd 8.2479, Sh 9.1908 kN/mm using the paper area order for Sh. Source effective yield secants in Stiffness D/E rows 3–8: pull Th 4.0, Sh 4.0, Th-Nd 3.8571 kN/mm; push Th 5.125, Sh 3.0, Th-Nd 3.1429 kN/mm. These much lower assembly secants are not elastic coupon tangent stiffness. Additional slip/connection flexibility, yielding and gauge definition need separate modeling/identification.

## 4. Actual experimental-versus-published ABAQUS numerical comparison

The FE tab contains 466 points. Force min/max = -79.3505 / 63.9518 kN; stroke min/max = -31.4776 / 32.0188 mm. Relative peak magnitude deviations against the complete measured Th sheet are -0.6556% compression and -1.2879% tension. Against measured cycle 14 (first nominal 32 mm amplitude, peaks -75.1457/+63.7968 kN), FE deviations are +5.5956% compression and +0.2429% tension. These are peak comparisons only, not aligned time-history RMSE, calibration or independent native reproduction. Paper p.9 Fig.8 explicitly notes FE one-cycle versus multi-cycle physical testing. Source paper reports successful Th and Sh protocol deformation capacities of 218 and 267 Delta_by; do not transfer those to the thesis braces or treat Th-Nd as qualified.

## 5. FVD papers — source-specific application

L011 Ömer F. Özkaya; Muhammed Gürbüz (2026), *Efficacy of fluid viscous damper placement strategies on the seismic response of an irregular high-rise composite building*, Bulletin of Earthquake Engineering 24:4377–4407, [10.1007/s10518-026-02428-6](https://doi.org/10.1007/s10518-026-02428-6). §§2.1–2.3 pp.4381–4382: ETABS v21 FNA, elastic frame and shell elements with nonlinearity confined to Maxwell FVD links, alpha 0.4, Taylor 17170. This is localized-link nonlinear analysis, not direct-integration RC yielding/FSAM wall verification. Apply as placement comparison and elastic-frame-with-nonlinear-links reference; do not transfer reduction percentages to the asymmetric 25-storey thesis model.

L017 Faisal Nissar Malik; Chinmoy Kolay (2023), *Optimal parameters for tall buildings with a single viscously damped outrigger considering earthquake and wind loads*, The Structural Design of Tall and Special Buildings 32:e2003, [10.1002/tal.2003](https://doi.org/10.1002/tal.2003). §§2–2.2 pp.3–4: 60-storey square-plan 210 m prototype, gross elastic members, one excitation direction, finite Maxwell stiffness, core-to-column stiffness ratio p, elevation eta and coefficient/exponent sensitivity. 44 far-field and 56 near-fault records. Reported eta 0.6–0.9 is a study-specific optimum range, not an adopted height for M0–M6. Use finite-stiffness and elevation sensitivity methodology; preserve 3D bidirectional asymmetry and all project load/mass policies.

## 6. Remaining acceptance gates

Measured BRB source acquisition and workbook audit now complete for this specific file. Native independent replay remains blocked: actuator stroke is not verified yielding-core displacement, specimen replicate identification is absent, and the local execution environment has neither OpenSeesPy nor XARA. Do not feed actuator stroke into the existing core-only replay/fatigue path. An assembly-level model with reviewed elastic transition and connection compliance and separately justified initial state is needed. Measured FVD histories still required. No native building case, coupled optimization, or engineering certification is claimed. Preserve 32 physical supports + 44 mesh transfer nodes, full gravity D+L+roof live and separate NBC 105:2025 Table 5-1 seismic mass.

## 7. Automated full-history peak comparison (2026-12-05)

The read-only audit now emits `fe_peak_comparison_full_measured_threaded` and `fe_peak_comparison_scope` using the actual loaded threaded and FE force histories. Signed extrema in kN are retained; percent difference in peak magnitude is 100*(FE peak/reference peak - 1), independently by sign. Missing sign returns null, empty or nonfinite histories fail. The scope is published single-cycle FE versus full measured history peaks only, per Fig. 8 (L059, p.9). It is not a cycle-aligned or experimental validation result. Existing source hash, source order, actuator-stroke limitation and acceptance booleans remain unchanged. The five synthetic helper checks were executed in an isolated harness; the original workbook has not been rerun.
