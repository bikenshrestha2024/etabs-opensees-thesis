# NBC 105:2025 stage-by-stage conformance status register, 2026-12-01

**Purpose:** one organised map of gravity, ESM, MRSM, linear and nonlinear time history, fibre sections, FVD and BRB: which module owns each, what was actually executed in this audit, and which gate is still open. It is a software-conformance register, **not** engineering acceptance of the building and **not** a statement that NBC 105:2025 is "fully implemented".

**Basis of this audit:** `main` at 48f6248, a headless Linux container with Python 3.13 and OpenSeesPy 3.8.0.0. The private ETABS model, source EDB/workbook hashes and a Windows/ETABS session were NOT available. The official NBC 105:2025 PDF was supplied later the same day and the numeric rules listed under "Official PDF re-read" were checked against it; the rest of the register still rests on the repo's transcription and public sources named below.

Read-first contract: 32 physical supports + 44 shear-wall mesh points PRESERVED (no source touched); gravity 1.0D+1.0L PRESERVED; NBC Table 5-1 seismic weight PRESERVED.

## Gate vocabulary (never merged)

`SOURCE_CHECKED` · `NUMERICALLY_CONVERGED` · `ETABS_OPENSEES_MATCHED` · `EXPERIMENT_VALIDATED` · `CODE_ACCEPTED`. A pass in one is not a pass in another. Nothing below reaches `ETABS_OPENSEES_MATCHED`, `EXPERIMENT_VALIDATED` or `CODE_ACCEPTED`.

## Executed in this audit

| Check | Result |
|---|---|
| Baseline full suite (`python -m pytest tests/`) before edits | 2356 passed, 90 skipped, 4 failed. All 4 are container artefacts: `PIL.ImageTk` missing (3 subtests) and a shallow clone that cannot run `git ls-tree` on an old SHA (`verify_review_ledger`). No code defect. |
| NBC 105 tests (`-k nbc105`) | 451 passed, 37 skipped |
| Full suite after the additions | 2366 passed, 90 skipped, the same 4 container-artefact failures (one failure caused by an unlisted new module was fixed by adding it to `components/sections/README.md`) |
| `Ch(T)` parity: `clause_04` vs `site_spectrum_and_scaling`, `equivalent_static/code_basis`, `equivalent_static/legacy_code_basis`; soils A–D × 14 periods 0–6 s, both methods | 0 mismatches at 1e-9 (the `nbc105_dual_target` copy has the same Table 4-1 constants but was not run) |
| Native FVD law: terminal velocity under constant force, four (alpha, Cd) pairs, kN-m-s | `P = Cd·v^alpha` reproduced (asserted within 1e-4; observed at most 1.2e-6 relative); element force equals P |
| `convert_fvd_cd_mm_to_m` | `Cd_m = Cd_mm·1000^alpha` reproduces the same physical force in mm and m (1e-12) |
| Native BRB Steel02 through `define_brb_core_material` + `corotTruss` | Elastic force = E·A·ε; force at 6·εy within 0.98–1.12·Fy·A; post-yield tangent equals b·E0 within 2 % |
| New Mander confined-concrete calculator | 7 hand-computed unit tests pass (see fibre sections below) |

New regression files: `tests/test_native_device_laws_20261201.py`, `tests/test_mander_confinement.py`.

## Official PDF re-read (2026-12-01, user-supplied file, text extracted with pdftotext)

| Item | Printed value in the PDF | Repo | Result |
|---|---|---|---|
| Table 4-1, Ta / Tc / Td / alpha | A 0.1/0.5/4.0/2.5; B 0.1/0.7/4.0/2.5; C 0.1/1.0/4.0/2.5; D 0.5/2.0/5.0/2.25; footnote: Ta = 0 for ESM | `TABLE_4_1` and ESM Ta = 0 | MATCH |
| Eq. 4.1(2), four branches to T = 6 s | 1+(alpha-1)T/Ta; alpha; alpha·Tc/T; alpha·Tc·Td/T² | `spectral_shape_factor` | MATCH |
| Table 5-1 live-load factors | Storage 0.60; other 0.30; roof nil | `LIVE_LOAD_FACTORS` | MATCH |
| §5.2 seismic weight | dead + factored seismic live between mid-heights | `seismic_weight_kN` (mid-height rule per status doc) | MATCH (wording) |
| Table 6-1 deflection scale factor | 1.0, 0.97, 0.94, 0.91, 0.88, 0.85 for 6 or more | `esm_deflection_factor` | MATCH |
| §5.1 period | lesser of Rayleigh and 1.25 × empirical (§5.1.3) | clause 5 module and status doc | MATCH |
| §6.1(1), §6.1(2), §6.2(1) | Cd = C/(Rμ·Ωu); Cd = Cs/Ωs; V = Cd·W | `base_shear_coefficient`, `base_shear` | MATCH |
| §6.3 k exponent | 1 for T ≤ 0.5; 2 for T ≥ 2.5; linear between | `distribution_exponent` | MATCH |
| §8.1.3 / §9.3.3 | fewer than 7 records: maximum; more than 7: average | `record_response_rule` | MATCH (exactly 7 unspecified, fails closed) |
| §9.3.2.1 | minimum 3 ground motions in 2D; 3 orthogonal pairs for 3D torsionally sensitive | `required_component_runs` | MATCH |
| §9.3.2.2(a-d) | target C(T)/Ωu over [Tn, √Rμ·T1]; factor 0.33–3; lower of the two component factors scales both | `target_spectrum_period_range`, `motion_scale_factor`, `pair_scale_factor` | MATCH, see interpretation note |
| §9.3.2.3(c) | two analyses per pair with the directions interchanged | `required_component_runs` (2 × pairs) | MATCH |
| §9.3.2.4 time step | not above digitization step; ≤ T1/100, Tn, 0.01 s | `history_time_step_limit_s` | MATCH (minimum of all four) |

**Applicability note (§9.3.2.2(c) vs (d)), corrected 2026-12-01 after the user's clarification:** the eight Soil-C pairs are already spectrally matched and scaled in SeismoMatch to the target spectrum and are used as-is for the nonlinear time history. The production loader (`components/inputs/records.py::_enforce_matched_scale`) rejects any extra scale other than 1.0 for SeismoMatch `Acc(g)` outputs, so the repo never re-applies a 0.33–3 factor to them. The stricter `pair_scale_factor` helper (rejects a pair if either independent factor is outside 0.33–3) is only reachable through the audit wrapper `paired_ground_motion_scale`, which is meant for ORIGINAL pre-matching factors. For the matched set it is therefore not a discard criterion. What remains unverified is the SeismoMatch session record of the original X/Y factors (§9.3.2.2(c)-(d)); it is not in the repo.

Not re-read in this pass: Table 5-2 rows, Tables 10-1 to 10-3, §3.2.1 applicability, §7.5 scaling, Annex A/B/C text.

## Stage map

### 1. Gravity (full 1.0D + 1.0L)
- **Owner:** `components/gravity/`, firewall tests `tests/test_nbc105_load_case_purpose.py`, `tests/test_read_first_engineering_contract.py`.
- **Status:** SOURCE_CHECKED (load-purpose ledger separates `GRAVITY_1.0D_1.0L` from seismic weight). Reaction mismatch is run-bound: 3041.266 kN (legacy gross shell) and 768.045 kN (ETABS-elastic rebuild); neither is pointwise accepted.
- **Open:** per-joint six-DOF reconciliation, 1200 rigid end-zone assignments versus fingerprints, mesh-edge force recovery. Needs the private EDB and a Windows ETABS session.

### 2. ESM (Clauses 3, 6)
- **Owner:** `components/nbc105/clause_06_equivalent_static.py`, `components/equivalent_static/`.
- **Checked:** `Cd,ULS = C(T1)/(Rμ·Ωu)`, `Cd,SLS = Cs(T1)/Ωs`, `V = Cd·W`, `k` = 1 for T ≤ 0.5 s, 2 for T ≥ 2.5 s, linear between, `Fi = V·Wi·hi^k / Σ Wj·hj^k`. The ULS/SLS coefficient forms and the `k` rule agree with the public NBC 105:2020 text; the 2025 printed pages were read only through the repo's transcription.
- **Open:** NBC 3.2.1 does not allow ESM-only primary design at about 95 m with T > 0.5 s; ESM here is the §7.5 base-shear reference for MRSM scaling. 25-storey direction/±5 % eccentricity and drift parity against ETABS.

### 3. MRSM (Clause 7)
- **Owner:** `clause_07_modal_response_spectrum.py`, `clause_07_missing_mass.py`, `components/response_spectrum/`.
- **Checked:** `Ch(T)` identical in all four implementations run (see above). The 2025 Soil D shape (plateau 2.25 up to 2.0 s, change of decay at 5.0 s) is corroborated independently by a published NBC 105:2025 study (J. Innov. Eng. Educ., nepjol 82600). Td = 4.0 s for Soils A–C and the full table are confirmed by the official PDF (see above).
- **Notable:** the 2025 shape is Td-based. The 2020 edition used a K-parameter descending branch, which gives noticeably lower values than the 2025 form (for Soil C at T = 2 s: 2020 form 1.0, repo 2025 form 1.25, from the public 2020 text as read; it is a different edition, not an error). Do not mix editions.
- **Open:** CQC/close-mode grouping, >33 Hz missing mass in native models, ETABS scale-factor workflows must keep unscaled drifts/displacements (§7.5).

### 4. Linear time history (Clause 8)
- **Owner:** `clause_08_elastic_time_history.py`, `components/linear_time_history/`.
- **Checked:** record rule (fewer than 7 → maximum, more than 7 → mean, exactly 7 fails closed). The project declares 8 records, so the mean rule applies only when all 8 complete.
- **Open:** native XY/YX histories; elastic member action divided by the reviewed ductility factor needs the approved design factor from the caller.

### 5. NLTHA (Clause 9)
- **Owner:** `clause_09_nonlinear_analysis.py`, `components/nonlinear_time_history/`.
- **Checked (code-reading plus existing tests):** `dt ≤ min(record dt, T1/100, Tn, 0.01 s)`, target range `[Tn, √Rμ·T1]`, scale 0.33–3, at least three pairs, XY and YX runs (2 × pairs for 3D), both pushover signs, lower-of-two component factor.
- **Open (P0):** first-step failure of the X-only wall case; all 224 full histories not run; nonlinear wall convergence; exactly-seven-record ambiguity (not triggered by the declared 8).

### 6. Nonlinear fibre sections
- **Owner:** `research_building_materials.py`, `components/sections/`, `Material_Catalog/`.
- **Finding:** the frame section builder assigns the SAME unconfined strength and strain parameters to cover and core (`core_fcc = cover fc`, `epsc0 = -0.002`, `fpcu = 0`). The file header says these are literature/assumption inputs, not project reinforcement. The repo had no confined-concrete calculation.
- **Added (earlier):** `components/sections/mander_confinement.py` (Mander, Priestley & Park 1988): `ke`, effective lateral pressure (smaller of the two directions, conservative), `f'cc`, `εcc`, and an ultimate-strain estimate whose coefficient the caller must state. It is input-driven, NOT wired to any project section and NOT an Annex A detailing check.
- **Added (literature route, user decision: no measured reinforcement exists):** Annex A §4.2.2/§4.2.3/§4.3 column minima as `rc_column_confinement_requirement` (equations 4.3.1 and 4.3.3 read from the printed page image), `column_confinement_from_detailing` (Mander), and `tools/build_literature_confinement_register.py`, which writes `docs/validation/20261201_LITERATURE_CONFINEMENT_REGISTER.{md,json}` for the two existing column templates. Status: `CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED`.
- **Result:** with Annex A minimum hoops (Ø12 at 100 mm, five legs each way) the 1100 mm column gives f'cc = 36.9 MPa (ratio 1.54), εcc = 0.00738, εcu = 0.0253 (coefficient 1.4) or 0.0131 (0.6); the 1250 mm column gives 35.5 MPa (1.48), 0.00680, 0.0232 / 0.0123. Both templates FAIL Annex A §4.2.2 on longitudinal ratio (0.65 % and 0.50 % against the 1 % minimum); transverse steel and spacing pass. The existing template values (44.1 MPa, -0.0046, -0.015) have no recorded origin.
- **Optional switch (2026-12-02):** `components/sections/column_confinement_option.py`, wired into `define_building_materials`. `OPENSEES_COLUMN_CORE_CONFINEMENT=LITERATURE_CODE_MINIMUM` (or config key `column_core_confinement`) replaces the column core with Mander values from Annex A §4.3 code-minimum hoops; `OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT` selects 0.6 (default) or 1.4. Columns only. The default stays `UNCONFINED`, so nothing changes unless the switch is set. Clause basis: the confined law is Mander et al. (1988), not NBC 105; NBC 105:2025 §9.3.1.1 and Annex A §4.3 justify a confined core only if the real columns meet §4.3. Label `CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED`. Both cases are to be reported; inputs are tabulated in `docs/validation/20261202_COLUMN_CONFINEMENT_CASE_PAIR.md`, results need the Windows OpenSeesPy run.
- **Not decided:** which case is the thesis baseline. That is the user's choice. The repo's approved-register reader needs the status `APPROVED_FROM_ETABS_DRAWINGS`, which literature values cannot honestly carry, so that path was not used.
- **Open:** project `εcu` coefficient/cap and hoop ultimate strain (assumed 0.10) are assumptions; beams, joints and walls are not covered; the template longitudinal ratios.

### 7. FVD
- **Owner:** `components/sections/devices.py`, `30_CALIBRATE_FVD_FROM_TEST.py`.
- **Status:** SOURCE_CHECKED + NUMERICALLY_CONVERGED for the constitutive law (above). No device is qualified.
- **Literature values already in the repo (policy of 2026-11-22, `docs/engineering/20261122_DIRECT_PEER_LITERATURE_NLTHA_PARAMETERS.md`):** C = 700 kN/(mm/s)^0.3, alpha = 0.3 (Yang et al. 2021: initial trial and also its stated upper limit for available products; optimised rows 635 and 665) which is 5560.3 in kN-m-s; the OpenSees Maxwell documentation example K = 300 kN/mm, Cd = 280.3 kN(s/mm)^0.3 (these numbers are not in Akcelyan, Lignos, Hikino 2018, whose tested dampers use alpha 0.38), a different, smaller device. alpha 0.3 is a design choice.
- **Update 2026-12-02 (user supplied the PDFs):** Korkmaz & Kirçil (2026) Table 4 gives C, stroke limit and the damper-with-brace stiffness k_db,NL for 100/250/500/750 kN devices (for example 750 kN: C = 981 kN·(s/m)^0.3, k_db,NL = 126 455 kN/m); see `docs/validation/20261202_LITERATURE_DEVICE_REGISTER.md`. The C = 700 kN·(s/mm)^0.3 device (5560 kN·(s/m)^0.3) is about 5.7 times that table's largest device and is not supported by it. k_db,NL is not a bare Maxwell K; its mapping to `ViscousDamper` K is still a project decision.
- **Open:** measured-data calibration per device; connection stiffness; double-counting with Rayleigh damping (default off).

### 8. BRB
- **Owner:** `components/sections/devices.py` (Steel02 + corotTruss).
- **Update 2026-12-02:** Guerrero Bobadilla et al. (2025) Table 5 gives a Steel02 set for BRBs (fye 300 MPa, b = 0.02, R0 25, cR1 0.925, cR2 0.15, a1 = a3 = 0.05, a2 = a4 = 1.0) and six test specimens (fy 316 MPa, post-yield 5-6 %, ω up to 1.6, β ≈ 1.2). The Table 5 set is the authors' frame-study model, not a fit to those tests. Inam & Dindar (2025) is an ETABS model and is not an OpenSees source. See the device register.
- **Literature values:** the repo's BRB card (`Material_Catalog/M30_Fe500_BRB.json`: Fy 355 MPa, E 200 GPa, b 0.01, core area 0.002 m2, 3 m yielding length) is a labelled hypothetical sizing assumption, NOT a published specimen. No published BRB parameter set was retrieved in this session (the fetch of R07, Guerrero Bobadilla et al. 2025, was not approved), so none is adopted here.
- **Status:** SOURCE_CHECKED + NUMERICALLY_CONVERGED for yield force and hardening slope. Steel02 is a calibrated idealisation: compression overstrength, fatigue, casing and connection eccentricity are NOT represented.
- **Open:** experimental calibration of `Fy`, `b`, `R0`, `cR1`, `cR2`, `a1–a4` per specimen; cumulative plastic ductility is a demand diagnostic only.

## Defects found and fixed

| Item | Change |
|---|---|
| Garbled docstring in `clause_04_seismic_hazard.spectral_shape_factor` (cross-reference note spliced into the summary line) | Docstring repaired; no behaviour change; Clause 4 tests pass |

## Open evidence that only the user's environment can close

1. ~~Official PDF re-read of Tables 4-1, 5-1, 6-1~~ DONE 2026-12-01 (see "Official PDF re-read"). Remaining PDF items: Table 5-2, Tables 10-1 to 10-3, §3.2.1, §7.5, annexes.
2. ETABS vs OpenSees per-joint six-DOF reaction comparison at the 32 supports.
3. Full-record NLTHA of the 8 Soil-C pairs with convergence logs. On 2026-12-02 the exported model folder (`D:\Thesis Opensees\ETABS 11-28-2026\2`) passed the six-file source preflight; the run then needs the registered SeismoMatch `Matched_*.txt` A/B pair (SHA256-bound), which was not in that folder.
4. Device values: a published damper stiffness K for the C = 700 device and a published BRB parameter set (Akcelyan 2018 and Yang 2021 were read in full and recorded in `verified_source_values`; the project device K for C = 700 and a BRB parameter set remain open). Wall values: the PEER Appendix B.3 set is already adopted; the remaining wall blocker is numerical convergence, not parameters.
5. Confinement: a switchable confined column core now exists (default off); choosing the baseline and running both cases on Windows are still open.

## NLTHA step register (2026-12-02)

The integrated step-by-step register is `docs/validation/20261202_NLTHA_VV_REGISTER.md` (12 steps, per-step tests, clauses, literature, blockers) with recorded test runs in `docs/validation/20261202_NLTHA_VV_RUN_EVIDENCE.json`. Hand-calculated Rayleigh (Chopra) and NBC 9.3.2 rule benchmarks are in `tests/test_nltha_literature_benchmarks_20261202.py`. Highest gate for every step is SOURCE_CHECKED. Steps needing a Windows run: S01, S03, S05, S07, S09, S11. Needing your data: S02, S08. Needing your decision: S04, S06, S10, S12.

## Literature values and source purity (2026-12-02)

All literature-based nonlinear values are held in `components/sections/verified_source_values.py` with source, locator and unit (register: `LITERATURE/Components/VERIFIED_SOURCE_VALUES.md`). `components/nonlinear_time_history/source_purity.py` reports which paper supplies each component and `--require-single-source` refuses a mixed run; the default basis `PEER_2015_12_SINGLE_SOURCE` passes. Kolozvari et al. 2019 (L094) was read in full: its FSAM nu 1.0 and SteelMPF a2 0.15 differ from the PEER card (0.8, 0.0015) and are recorded as `DIFFERS_DOCUMENTED` without changing the model. Rules for all assistants: `engineering/rules/LITERATURE_VALUES_AND_NLTHA.md`. Last full suite: 2578 passed, 63 skipped.
