# rayleigh.py — source documentation

The empirical-first runner rejects inherited gravity-only or uplift profiles. It records the preload profile and each direction's built elastic stiffness basis in the Rayleigh JSON. The directional sequence remains the amplified empirical ESM seed, fresh torsion-suppressed gravity equilibrium, then one centered elastic perturbation and the §5.1.1 quotient. The quotient uses the project NBC constant of 9.81 m/s². The signed ETABS EQ P-Delta cases required by the project for separate initial-state checks are outside this centered calculation.

**Python source:** [components/modal/rayleigh.py](../../../../components/modal/rayleigh.py)
**Git baseline content SHA:** 6c51ad3127a799fb4270cb14918ff92cca8bb50d
**Subsystem:** Modal analysis and numerical damping
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the modal implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

**Single-source NBC factors (2026-12-19).** The NBC 105:2025 factors this module uses (Table 5-1 seismic weight, §3.6 lambda, §3.6.2 orthogonal 0.3 and Table 3-1, as applicable) are imported from [components/nbc105/constants.py](../../../../components/nbc105/constants.py) instead of being typed here; public names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## Empirical ESM reference before Rayleigh

The current ESM GUI supplies the selected soil, hazard and structural-system factors with the source-matched storey ledger. The runner computes the amplified empirical period and uses the usual NBC equivalent-static coefficient and height distribution before each directional solve. The centered floor force and incremental translation arrays are saved with the model, configuration and ledger fingerprints. Each final sign and eccentricity combination uses the applicable axis and stiffness state's adopted period.

The importer reconstructs every reference force using the original storey ledger and checks the Rayleigh quotient independently. Changing the source ledger, effective wall area, hazard or system factors requires a matching new preliminary result for automatic use. Legacy small-reference and manual period inputs remain available for diagnostic comparison. A centered OpenSees run does not establish native ETABS P-Delta case equivalence. [NBC 105:2025, §§5.1 and 6.3](https://www.dudbc.gov.np/pages/building-code/)

## November 11, 2026: all-storey and source-model safeguards

The preliminary X/Y Rayleigh runner now calls the all-storey audit helper
([source guide](rayleigh_ledger_audit.py.md)) to reject duplicated or missing
model diaphragm/master-node records and independently reconstruct the
period from every recorded `Wi`, `Fi`, `di`. The original exported V123
compatibility entry is preserved. This is still **not** confirmation that
every seismic-mass-bearing floor was recorded in the original ETABS export.

The `Aw` inputs must be source-matched original workbook values or
explicitly labelled engineering diagnostics. Never infer NBC §5.1.2
acceptance from a continuous-through-height geometric projection.
ETABS model-identity, stiffness/P-Delta, gravity, first-storey wall
openings, centre-of-mass coordinates and torsion-suppressed displacement
must be checked independently before declaring physical equivalence.


## 2026-11-12 full §5.1.1 spreadsheet reconstruction

The native Rayleigh runner now writes live Excel formulas on each `X Rayleigh` and `Y Rayleigh` sheet: columns G/H are respectively `Wi*di²` and `Fi*di`; the sum line and `2*PI()*SQRT(SUM(G)/(9.81*SUM(H)))` independently reconstruct the Python result. Each sheet records reference-force scale and total, **reference force exponent k selected from EMPIRICAL T (not ESM design adopted period)**, state ULS/SLS, source model SHA256, reconciled weight-ledger SHA256 and a structural equivalence warning. Code also writes raw numerator, denominator, reference force sum and exponent in JSON.

The reference-force profile is **not** the finally adopted NBC §6.3 force distribution whenever its k differs from k(T_design); do not silently equate or overwrite them. Reference-force amplitude cancels only for fixed linear stiffness and unchanged shape; check 0.5%, 1% and 2% cases for an unexpectedly nonlinear tangent. For current screenshots, X reference k≈1.542512, Y≈1.518792, whereas NBC adopted ESM X k≈1.740640, Y≈1.710990. Independently reproduce the 25 source `Wi Fi di` rows before accepting the displayed 3.89851s/5.59044s as verified physical periods.

Source: NBC 105:2025 §5.1.1 printed p.28, https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf .
Review: [20261112_RAYLEIGH_PERIOD_AND_NBC_SECTION6_FULL_AUDIT.md](../../../../REVIEW_MAIN/02_ESM/20261112_RAYLEIGH_PERIOD_AND_NBC_SECTION6_FULL_AUDIT.md).

## V126 retained-DOF correction

The preceding V123 workflow and values are historical. OpenSees 3.8.0 can accumulate the retained diaphragm translation when RZ is fixed and the reference load advances through multiple steps. The V126 runner uses one lateral Newton step and reads the shared translation from the constrained floor nodes. It verifies rotation, within-floor translation agreement, load factor, signed reaction equilibrium, and all-storey coverage. The JSON preserves master translation as a diagnostic and labels the verified displacement basis. See [native replays, NBC period calculation and literature](../../../validation/20261118_RAYLEIGH_RETAINED_DOF_CORRECTION.md).

## 2026-11-21 clause 5 routing and ledger convention

Empirical and amplified periods come from `empirical_period_s` / `amplified_period_s` in the [clause 5 module](../nbc105/clause_05_dynamic_characteristics.py.md) (same operation order as before). Eq. 5.1(1) is still evaluated in this file, not by the module; its g is the shared `GRAVITY_M_S2` (9.81 m/s^2, USER_DECISION 2026-11-21, [constants guide](../nbc105/constants.py.md)) in the Eq. 5.1(1) denominator, the audit JSON `gravity_acceleration_m_s2`, `verify_rayleigh_sum` and the workbook formula, so Rayleigh T is about 0.017 % longer than with the printed 9.81. The story weights `Wi` it consumes come from the assembly ledger, which now follows the NBC 105:2025 §5.2 mid-height rule (re-assemble exports; saved ledgers carry the old next-floor-above assignment).


## 2026-11-22 authoritative §5.1 pipeline and source guard

The complete runner now calculates each `Wi` through `components.nbc105.clause_05_dynamic_characteristics.seismic_weight_kN` (§5.2, Table 5-1), each raw directional `T_R` through `rayleigh_period_s` (§5.1.1), and each adopted period through `adopted_period_s` (§5.1.3, `min(T_R,1.25*T_emp)`). `components.modal.rayleigh_ledger_audit.verify_rayleigh_sum` is its independent all-storey numerical reconstruction, now using the same canonical calculation. The two paths still independently assemble input terms; no 25-storey native model was rerun during this change.

The direct CLI/function entry invokes `components.inputs.project_workbooks.require_source_state` to reject `ULS` versus an explicitly labelled `SLS` EDB (and vice versa), just as the GUI does, and records the state evidence. Matching source path labels are **not a source EDB SHA or stiffness parity test**. The supplied 2026-11-22 log has a ULS-only source; the cross-state block is correct.

**Erratum:** The prior 2026-11-21 paragraph stating that a calculation with `g=9.81` produces a period 0.017% longer than the *printed `g=9.81`* is internally contradictory. The active shared constant is `9.81`; any historical comparison must name its **different** numerical `g` and full source model identity. This erratum supersedes that sentence.

See [live Clause 5 matrix](../../../nbc105/clause_05_dynamic_characteristics_matrix.md) and [review of the current supplied ESM run](../../../../REVIEW_MAIN/02_ESM/20261122_RAYLEIGH_NBC_PERIOD_AND_LOG_SOURCE_AUDIT.md).

2026-11-30: Both empirical and legacy reference routes require SEISMIC_SOURCE and the actual assembled Table 5-1 evidence. Reaction sums use the selected solver support tags rather than the raw exported restraint list. Native full-building revalidation remains pending.
