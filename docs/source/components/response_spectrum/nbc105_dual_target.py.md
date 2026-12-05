# nbc105_dual_target.py

**Source:** [nbc105_dual_target.py](../../../../components/response_spectrum/nbc105_dual_target.py). Pure standard-library implementation of NBC 105:2025 Figure 4-2 Eq 4.1(2), Table 4-1, and RC dual system Table 5-2. It creates physically different C/D targets for ULS `C_h(T)*Z*I/Omega_u`, with `Omega_u=1.4`, `R_mu=3.5` and `Omega_s=1.2`.

**Inputs:** actual documented design zoning `Z`, importance `I`, soil type C or D, period grid between 0–6s. All numeric inputs are checked. No blanket assumption of Z=.35/I=1 or of Soil C/D site eligibility.

**Outputs:** two independent CSVs and manifest JSON, neither of which is a matched-accelerogram validation.

Choose a fresh output folder for each target set. The writer validates the factors and checks for existing target CSVs or metadata before creating files.

**Tests:** `tests/verify_nbc105_dual_target.py` verifies the official piecewise formulas for both types and checks that a D curve fails a C-target comparison.

[Full instructions](../../../programs/34_NBC105_RC_DUAL_SOIL_C_D_TARGETS.md).

## 2026-12-04 — scoped review

The authoritative numerical shape and soil table are in `components.nbc105.clause_04_seismic_hazard`; system factors use `table_5_2_system_factors(19)` from Clause 5. Module 34 retains its compatibility exports, filenames and CSV columns. The generator checks the complete integer nanosecond grid and finite factors before writing, keeps the arithmetic order, and evaluates the exact serialized periods. No extrapolation or SLS target is introduced. Metadata gains target SHA-256 hashes and period count; the verifier reports observed domain and does not claim missing-period coverage or engineering approval. See the program guide and the official PDF for the checked printed provisions. Tests cover invalid grids, exact endpoints, manifest hashes, every exported ordinate and malformed CSV rows. The point cap is a software resource policy, not a seismic requirement; multi-file publication is nontransactional. Native ETABS, source matching and site evidence remain unverified.

The downstream plotter delegates CSV parsing to `load_target_csv`; the historical `period_s` alias is accepted only in the absence of `T_s`. The canonical writer remains unchanged. The plotting regression directly invokes the entry point with a generated C target and legacy CSV (no building cases).

The shared target reader rejects malformed CSV quoting before comparing or plotting ordinates. For example, a malformed `"0.2"5` field cannot be read as `0.25` and reported as a match.


### 2026-12-05 — Module 19 target verification

The numerical target formula, grid, CSV schema and manifest are unchanged. Verification counts every mismatching ordinate but retains at most the first 20 diagnostic records in input order. Zero ordinates are mismatches even if the absolute tolerance would otherwise hide them; the generic CSV reader remains unchanged for plotting compatibility. The absolute tolerance is a numerical comparison setting, not a code or spectrum-matching acceptance limit. The new regression cases cover zero ordinates under a small positive declared importance factor (synthetic edge case, not a proposed design value) and 31 mismatches with ordered first-20 reporting. No site, system, ground-motion or native building verification follows from these checks.
