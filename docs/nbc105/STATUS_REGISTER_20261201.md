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

**Interpretation note (§9.3.2.2(c) vs (d)):** the text says the factor for all ground motions shall be 0.33–3 and, for 3D, the lower of the two component factors scales both. `pair_scale_factor` rejects a pair if EITHER independent factor is outside 0.33–3, even when the lower (adopted) factor is inside. That is stricter than the printed text can be read to require (e.g. X = 3.5, Y = 1.0 adopts 1.0 but the repo discards the pair). It is conservative; keep it but record it as a project interpretation, not a printed requirement, and confirm with the supervisor before reporting that a pair was "discarded by NBC".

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
- **Added:** `components/sections/mander_confinement.py` (Mander, Priestley & Park 1988): `ke`, effective lateral pressure (smaller of the two directions, conservative), `f'cc`, `εcc`, and an ultimate-strain estimate whose coefficient the caller must state. It is input-driven, NOT wired to any project section and NOT an Annex A detailing check.
- **Open:** supply the real hoop/bar data from the verified source model; calibrate; decide the project's `εcu` coefficient and cap and record the source; wall fibre/FSAM calibration.

### 7. FVD
- **Owner:** `components/sections/devices.py`, `30_CALIBRATE_FVD_FROM_TEST.py`.
- **Status:** SOURCE_CHECKED + NUMERICALLY_CONVERGED for the constitutive law (above). No device is qualified: `Cd`, `alpha`, `K` must come from a datasheet or test.
- **Open:** measured-data calibration per device; connection stiffness; double-counting with Rayleigh damping (default off).

### 8. BRB
- **Owner:** `components/sections/devices.py` (Steel02 + corotTruss).
- **Status:** SOURCE_CHECKED + NUMERICALLY_CONVERGED for yield force and hardening slope. Steel02 is a calibrated idealisation: compression overstrength, fatigue, casing and connection eccentricity are NOT represented.
- **Open:** experimental calibration of `Fy`, `b`, `R0`, `cR1`, `cR2`, `a1–a4` per specimen; cumulative plastic ductility is a demand diagnostic only.

## Defects found and fixed

| Item | Change |
|---|---|
| Garbled docstring in `clause_04_seismic_hazard.spectral_shape_factor` (cross-reference note spliced into the summary line) | Docstring repaired; no behaviour change; Clause 4 tests pass |

## Open evidence that only the user's environment can close

1. ~~Official PDF re-read of Tables 4-1, 5-1, 6-1~~ DONE 2026-12-01 (see "Official PDF re-read"). Remaining PDF items: Table 5-2, Tables 10-1 to 10-3, §3.2.1, §7.5, annexes.
2. ETABS vs OpenSees per-joint six-DOF reaction comparison at the 32 supports.
3. Full-record NLTHA of the 8 Soil-C pairs with convergence logs.
4. Device and wall experimental calibration.
5. Project reinforcement register for confinement.
