# NBC 105:2025 §7 — modal response spectrum

**Source:** The user's NBC 105:2025 second revision PDF, **printed pp. 40–41** (PDF page = printed page +23 in this range).

**Canonical module:** `components/nbc105/clause_07_modal_response_spectrum.py` — source-grounded numerical reference layer, not automatic proof of project compliance.

**Reference operations:** ULS modal coefficient and signed story forces, directional mass participation, equal-damping CQC, closely spaced SRSS groups, and force-only scaling. See the [Section 7 desktop review](../ui/nbc105_section7.py.md).

**Missing-mass correction:** The [companion module](clause_07_missing_mass.py.md) owns the 33 Hz split and residual arithmetic. The production solver blocks export when extracted high-frequency modes require model-bound residual response inputs. The 90% screen evaluates supplied modal evidence.

**Example:** `force_only_scale(esm_shear=100,mrsm_shear=50,member_forces=[10],story_shears=[30],base_reactions=[-50],drifts=[.003],displacements=[.2])`

**Tests:** `tests/test_nbc105_clauses_02_03_06_10.py` includes numerical and rejection tests. Actual ETABS and OpenSees analyses are outside this reference-only run; the linked desktop calculation routes reuse this module.

## Canonical CQC kernel integrated with native MRSM (2026-11-21)

`cqc_correlation_matrix(omega_rad_s,damping_ratio=0.05)` is pure Python and implements the former MRSM kernel's equal-modal-damping correlation expression for `§7.4`. All `omega_rad_s` are positive finite rad/s, ratio is positive finite and damping is positive and not greater than 5% under the active elastic MRSM settings. `components.response_spectrum.model_analysis.cqc_matrix` now delegates and returns the same NumPy matrix. Existing `combine(values,rho)` remains in the solver package, so vectorized envelope operations are unchanged.

Numerical test: `tests/test_nbc105_source_numerical_integrity_v2.py`. No native nonlinear time history or ETABS equivalence inference.

**Modal mass coverage to 100 percent (added 2026-11-26):** `modal_mass_participation_profile(per_mode_percent, periods_s=None)` and `modal_mass_participation_by_direction` give the cumulative effective mass out to 100 percent, `reached_90_at_mode`, `reached_100_at_mode`, `period_at_90_s`, `compliant_90` (threshold stays 90 percent, printed 7.3 p. 40) and a per-mode `regions` list (`REQUIRED_FOR_90` with `highlight_90_region`, `BEYOND_90_TO_100`, `BEYOND_100`). `components/modal/analysis.py::run_nbc105_modal_audit` stores them under `mass_coverage`, `reached_90_at_mode`, `reached_100_at_mode` and per-row `mass_region_X/Y`. Tests: `tests/test_nbc105_followup_modal_mass.py`.

## 2026-12-02 — invariant CQC damping factors

Reuse `8*damping*damping`, `4*damping*damping` and `1+beta` without changing multiplication order, division, exponentiation, per-pair finite checks, matrix ordering or forced unit diagonal. No triangle mirroring, rounding, solver options, frequency selection or force scaling changes. NBC 105:2025 §7.4 and §7.5, printed p. 41, checked against the official DUDBC PDF on 2026-12-02; the existing correlation expression is not printed in NBC. The production MRSM wrapper continues to delegate unchanged.

Local CPython 3.13.5 Linux x86_64 benchmark of transcribed old/new calculation loops: 160 frequencies `0.5 + 2.3*i`, damping 0.05, 20 matrices per repetition, nine alternating pairs; median 167.020364 -> 133.142486 ms (1.25445x; 20.28% less elapsed). Separate seeded binary comparison: 672420 entries, counts 1/2/4/40/80/160, four damping ratios, repeated frequencies, all identical. Peak memory not measured. No total MRSM or native performance claim. Raw timings and fixture in `engineering/agent_edits/2026-12-02/cqc-invariant-damping.json`. Added production regression to `tests/test_nbc105_source_numerical_integrity_v2.py`; CI and native validation pending at creation.
