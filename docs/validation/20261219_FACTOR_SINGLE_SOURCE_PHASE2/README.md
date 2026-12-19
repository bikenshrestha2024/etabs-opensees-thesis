# NBC 105:2025 factor single source — Phase 2, 2026-12-19

**Status:** `SOURCE_CHECKED` for the code values only.
- Not done: `NUMERICALLY_CONVERGED`, `ETABS_OPENSEES_MATCHED`, `EXPERIMENT_VALIDATED`, `CODE_ACCEPTED` are all **NOT_VERIFIED**.
- No ETABS run and no OpenSees run was made.
- No load factor, mass, mesh, support, stiffness value or model behaviour changed: every value is the same number as before.
- The only change is where each number is written.

**Physical model contract (unchanged):** 32 physical supports plus 44 shear-wall mesh points. The full-gravity benchmark (1.0D + 1.0L) is separate from the NBC 105:2025 Table 5-1 seismic weight.

**Base and branch:** base commit `9819428`, branch `claude/sweet-johnson-1k4z6x`. Phase 1 evidence (the read-only audit) is in [../20261219_LOAD_PURPOSE_FIREWALL_AUDIT/](../20261219_LOAD_PURPOSE_FIREWALL_AUDIT/README.md) and is left as it was.

## What changed

Each printed factor is now typed once, in [components/nbc105/constants.py](../../../components/nbc105/constants.py) (the module the repository already names as the home of shared NBC constants). Every other module derives its copy and keeps its public name and keys. The single definitions are:

| Constant | Printed source | Value |
|---|---|---|
| `NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS` | NBC 105:2025 §5.2 Table 5-1, printed p. 30 (PDF p. 53) | dead 1.0, storage 0.6, other 0.3, roof 0 ("Nil") |
| `NBC105_3_6_LAMBDA` | §3.6 λ, printed p. 20 (PDF p. 41) | storage 0.6, other 0.3 |
| `NBC105_3_6_2_ORTHOGONAL_FRACTION` | §3.6.2, printed p. 20 | 0.3 |
| `NBC105_TABLE_3_1_FLEXURAL` | §3.4 Table 3-1, printed p. 19 (PDF p. 40) | six components, as (ultimate, serviceability) |

`components/model/load_case_purpose.py` still owns the load-purpose logic and `GRAVITY_ONLY_FACTORS` (1.0 everywhere). The IS 16700:2023 §7.2(d) factors still have one definition, `IS16700_INITIAL_PDELTA_FACTORS` in `components/model/analysis_basis.py`. The inline 1.20 / 0.50 / ±1.50 values in `initial_pdelta_combinations` now read from that definition.

### Copies Phase 1 missed

Phase 1 counted 16 dictionary copies in 7 files. Two new detector kinds in the audit found more copies in active code, typed as arithmetic and so invisible to the dictionary scan. Both counts were taken on base `9819428`:

- **20 inline products in 9 files**, such as `0.60*storage`.
- **3 conditional λ choices in 2 files**, such as `.6 if occ == "storage" else .3`.

They sit in:
- `model/assembly.py`
- `modal/rayleigh.py`
- `modal/rayleigh_mass_audit.py`
- `nbc105/linear_foundation_combinations.py`
- `sections/fvd_outrigger_integration.py`
- `validation/etabs_lot_consistency.py`
- `validation/design_checks.py`
- `nbc105/clause_03_scope_of_analysis.py`
- the ESM `calculate_esm` sums

All of them equal the printed values, and all now read from the constants.

## Proof that nothing moved

| Check | Result |
|---|---|
| `BEHAVIOUR_PARITY_BASE_VS_PHASE2.json`: 38 objects and function results imported from a clean worktree of `9819428` and from this tree. Covers the factor maps, the ESM storey weights and forces, the clause 3 and design-check combination lists, and the IS P-Delta cases. | 38 of 38 identical |
| `FACTOR_SINGLE_SOURCE_PARITY.*`: 111 values, each checked as copy = constant = printed value in `CODE_VALUE_LOCATORS.csv` | 111 PASS, 0 FAIL |
| `firewall_audit_after.json`: active independent literals, duplicate families, active mismatches | 0, 0, 0 (Phase 1: 16, 2, 0) |
| `tests/test_nbc105_factor_single_source.py` | Regression gate: fails if an active file retypes a factor |
| Full test suite | Only the failures the base also has: scipy, openseespy and Tk are absent in this container. Details are in the agent-edit manifest. |

## Files here

| File | Use |
|---|---|
| `FACTOR_SINGLE_SOURCE_PARITY.docx` | Word table, one row per value: module, attribute, value, locator ID, table, printed page, PDF page, PASS/FAIL. Includes the chart. |
| `FACTOR_SINGLE_SOURCE_PARITY.csv` | The same data with every column (code, clause, source constant). |
| `FACTOR_SINGLE_SOURCE_PARITY.xlsx`, `FIREWALL_AUDIT.xlsx` | Filterable workbooks. **Local only, not committed:** the repository `.gitignore` excludes `*.xlsx`. Regenerate them with the commands below. |
| `FIREWALL_AUDIT_REPORT.docx`, `firewall_audit_after.json`, `charts/01–04` | The Phase 1 audit rerun after the change. |
| `charts/05_single_source_parity.png` | Copies checked per constant, PASS against FAIL. |
| `BEHAVIOUR_PARITY_BASE_VS_PHASE2.json` | The before/after objects, side by side. |
| `PRIVATE_LOCAL_ONLY/` | **Not committed.** Cropped code-page excerpts. The standards are copyrighted. |

Regenerate:

```bash
python tools/factor_single_source_parity.py --out docs/validation/20261219_FACTOR_SINGLE_SOURCE_PHASE2
```

```bash
python tools/audit_load_purpose_firewall.py --json docs/validation/20261219_FACTOR_SINGLE_SOURCE_PHASE2/firewall_audit_after.json --report-dir docs/validation/20261219_FACTOR_SINGLE_SOURCE_PHASE2
```

## Not done here (separate tasks)

1. **OPEN_N1:** roof live load in the §3.6 combinations as other usage, λ = 0.3, flagged `PROFESSIONAL_INTERPRETATION_REQUIRED`. This is a behaviour change, so it is kept out of this value-preserving task.
2. **§3.6.1 combination coefficients** (1.2, 1.5, 0.9, 0.5, and so on) are still typed in `code_basis`/`legacy_code_basis`, `load_accounting.NBC105_COMBINATIONS`, `clause_03_scope_of_analysis` and `validation/design_checks`. They equal the printed values (registry `NBC-3.6.1-C1..C4`) and are the next consolidation candidate.
3. `code_basis.py` and `legacy_code_basis.py` remain a near-clone pair (the legacy module still serves `components/ui/nbc105_settings_panel.py`). Merging them is Phase 3.
4. Stale mirrors (`Saved_Project_V156/`, test fixtures) still carry the old literals. Open PR #655 freezes `Saved_Project_V156`. They are evidence and were not edited.
