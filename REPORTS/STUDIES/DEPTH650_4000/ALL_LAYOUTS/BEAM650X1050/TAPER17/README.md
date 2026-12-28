# Taper17 • M0–M6 input release and Loma Prieta audit

[Excel workbook](Depth650_Taper17_M0-M6_Loma_Prieta_2026-12-28.xlsx) · [Word report](Depth650_Taper17_M0-M6_Loma_Prieta_2026-12-28.docx) · [Reproduction and model archives](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261228_TAPER17)

## Decision

Keep the P36 queue separate. No revised layout has yet passed the complete gravity, P–Δ, ESM, MRSM, independent frame, local capacity and history review. The comparison does not establish final sections. Revisit revised sizing as matching results finish. Keep the 2.75 brace comparison as a sensitivity remark.

## Revised inputs and early results

- [Input ledger](Taper17_inputs.csv), [inverted V geometry](Inverted_V.csv), [empirical periods](Geometry.csv) and [Fe550 sections](Sections.csv) cover M0–M6. The plate schedule is 55/55/45/45 mm followed by P36 inside the 600 mm walls. CHS 406.4 × 20 mm legs remain. Each inverted V has a 3.0 m horizontal projection per leg, 3.8 m rise and 4.8415 m centreline length. Storeys 13 and 25 are 3.8 m. The others are 4 m.
- [M0 initial results](M0_initial.csv) and [200 storey rows](M0_initial_profiles.csv) come from the corrected isolated runtime. The M0 applied gravity load and total reaction match at 353,915.869 kN. Initial drift amplification at the controlling levels is 1.01167 in X and 1.01558 in Y. The eight combinations test second-order sensitivity. They do not replace complete ULS and SLS checks.
- [Original P36 periods](Baseline_Periods.csv), [gravity](Baseline_Gravity.csv), [static shares](Baseline_ESM_shares.csv), [modal results](Baseline_MRSM.csv), [geometry](Baseline_Geometry.csv) and [stage records](Baseline_Stages.csv) provide reference values only. Compare the Rayleigh result with 1.25 times the empirical period in the same direction. Check the independent 25% frame design and the non-roof column-to-beam moment capacity ratio above 1.2. See [NBC 105:2025, §§1.3, 3.2.1, 4.1.3.1, 5.1, 7 and Annex A §4.4.4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf).

## Original P36 Loma Prieta, ULS

The [manifest](Loma_manifest.csv) identifies 14 completed windows. [Peaks](Loma_response.csv), [floor profiles](Loma_floor_profiles.csv) and [load path](Loma_load_path.csv) reconstruct the displayed response. [Beam axial settings](P36_beam_axial.csv) document the release. Check restraint sensitivity before accepting the axial transfer mechanism. Repeat M0–M5 XY for missing plate components and M0 YX for three missing forces at the end. Earlier records are preserved.

[Damper records](Loma_devices.csv), [work](Loma_energy.csv), [layout changes](Loma_FVD_changes.csv), [pairs](Loma_FVD_pairs.csv), [axis totals](Loma_FVD_by_axis.csv) and [storey forces](Loma_outrigger_shear.csv) show simultaneous actions. All 160 device records have positive net work. M6 lowers Y drift relative to M5 but increases X roof response in both orientations. Replacing braces also changes stiffness. The strongest evidence for the damping contribution will be a matched test holding the remaining steel geometry and mass fixed.

The archive includes the independent force audit and seven revised section maps. Original P36 evidence remains in [the study record](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/afb03b70/docs/validation/20261227_DEPTH650_4000/QuickResults).
