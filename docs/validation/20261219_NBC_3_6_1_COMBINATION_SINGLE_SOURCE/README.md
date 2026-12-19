# NBC 105:2025 §3.6.1 combination coefficients — single source, 2026-12-19

**Status:** `SOURCE_CHECKED` for the code values only.
- Not done: `NUMERICALLY_CONVERGED`, `ETABS_OPENSEES_MATCHED`, `EXPERIMENT_VALIDATED`, `CODE_ACCEPTED` are all **NOT_VERIFIED**.
- No ETABS run and no OpenSees run was made.
- No value or behaviour changed. The only change is where each number is written.

**Physical model contract (unchanged):** 32 physical supports plus 44 shear-wall mesh points. The full-gravity benchmark (1.0D + 1.0L) is separate from the Table 5-1 seismic weight.

**Base and branch:** follows [Phase 2](../20261219_FACTOR_SINGLE_SOURCE_PHASE2/README.md) (commit `358a974`), branch `claude/sweet-johnson-1k4z6x`.

## Printed source, checked on the page image

NBC 105:2025, Second Revision. PDF SHA256 `9136fd6c…21ea1e`; the full hash is in the registry.

| Value | Where printed | Registry ID |
|---|---|---|
| 1.2 DL + 1.5 LL | §3.6.1 Eq. 3.6(1), printed p. 19 (PDF p. 40) | `NBC-3.6.1-C1-DL`, `-C1-LL` |
| 1.2 DL + 0.5 LL + S | same | `NBC-3.6.1-C2-DL`, `-C2-LL`, `-C2-S` |
| DL + λ LL ± E | same; λ from §3.6, printed p. 20 | `NBC-3.6.1-C3-DL`, `-C3-E` |
| 0.9 DL ± E | same | `NBC-3.6.1-C4-DL`, `-C4-E` |
| S = 1.2 S_so (snow) | where-block, printed p. 19 | `NBC-3.6.1-S-SNOW` |
| S = 1.2 S_lp (static liquid), 1.5 S_ep (earth pressure) | where-block, printed p. 20 (PDF p. 41) | `NBC-3.6.1-S-LIQUID`, `-S-EARTH` |

§3.6.2 Eq. 3.6(2) on printed p. 20 repeats the same coefficients for non-parallel systems.

The equation glyphs are font-encoded in the PDF text layer, so the coefficients were read from the page image. The S multipliers were read both from the text and from the image.

The 12 new numeric rows sit beside the existing expression rows `NBC-3.6.1-C1..C4`.

## What changed

The coefficients are typed once, in `components/nbc105/constants.py`:
- `NBC105_3_6_1_COMBINATIONS`
- `NBC105_3_6_1_S_MULTIPLIERS`

The IS 16700:2023 §7.2(d) factors keep their one definition in `components/model/analysis_basis.py`.

The audit's new `COMBINATION_COEFFICIENT` detector found 42 retyped coefficients in 6 files on commit `358a974`. Two more IS 16700 copies turned up in the grep check. All of them now read from the single source:

| File | What was typed |
|---|---|
| `components/model/load_accounting.py` | `NBC105_COMBINATIONS` numbers; `1.2*d + 1.5*l`, `0.9*d ± e` in `factored_component_loads` |
| `components/equivalent_static/code_basis.py`, `legacy_code_basis.py` | `NBC105_LOAD_FACTORS` combination entries and S multipliers |
| `components/nbc105/clause_03_scope_of_analysis.py` | LSM rows of `load_combination_coefficients`; S multiplier map |
| `components/validation/design_checks.py` | gravity, S-action, seismic and uplift rows of `combinations` |
| `components/validation/eq_pdelta_case_contract.py` | IS 16700 1.2 / 0.5 / 1.5 by ETABS pattern name |
| `components/model/eq_pdelta_initial_tangent.py` | IS 16700 1.2 / 0.5 by pattern name and the inline 1.5 × EQ load |

**Left as typed, on purpose:**
- **§3.7 working-stress rows in `clause_03`** (DL 1.0, LL 1.0, 0.7 E, 0.7 DL). This is a different clause and has no duplicate.
- **`Roof Live` 0.0 in the IS initial map.** This is the workflow's choice, not an IS value.
- **The label strings**, such as `"1.2 DL + 1.5 LL"`. A test checks every label in `load_accounting` against its numbers.
- **`components/validation/etabs_wall_combinations.py`.** It describes the 24 combinations in the user's ETABS file, including 1.5DL, which is not an NBC combination.

## Proof that nothing moved

| Check | Result |
|---|---|
| `BEHAVIOUR_PARITY_BEFORE_AFTER.json`: 43 objects and function results imported from a clean worktree of `358a974` and from this tree | 43 of 43 identical |
| Same 43 items, in detail | Includes 64 clause 3 combination lists (every occupancy, system, LSM/WSM and S source), 4 design-check lists, both `factored_component_loads` outputs and the IS P-Delta pattern maps |
| Phase 2 before/after comparisons, rerun | identical |
| `FACTOR_SINGLE_SOURCE_PARITY.*`: copy = constant = printed value | 166 PASS, 0 FAIL (Phase 2 had 111) |
| `firewall_audit_after.json`: active independent literals, duplicate families, mismatches | 0, 0, 0 |
| `tests/test_nbc105_factor_single_source.py` | 16 tests, including the labels and every detector form |

## Files here

| File | Use |
|---|---|
| `FACTOR_SINGLE_SOURCE_PARITY.docx` / `.csv` | One row per value: module, attribute, value, locator ID, table, printed page, PDF page, PASS/FAIL |
| `FIREWALL_AUDIT_REPORT.docx`, `firewall_audit_after.json`, `charts/` | The audit after the change. Chart 05: copies per constant. |
| `*.xlsx` | **Local only, not committed** (`.gitignore` excludes `*.xlsx`). Regenerate with the tool commands in the Phase 2 README. |
| `PRIVATE_LOCAL_ONLY/` | **Not committed.** Code-page crops; the standards are copyrighted. |

## Known limits

- The detector searches for the printed numbers. A unity coefficient (DL 1.0) is therefore not searched for.
- A value swapped between two printed entries is found but still reads as printed. Example: earth pressure typed as 1.2, the snow value.
- Wrong numbers are caught at the single definition, which is tested against the registry.

## Still open

1. **OPEN_N1:** roof live load as other usage, λ = 0.3, in the §3.6 combinations. This is a behaviour change and has not been made.
2. Merging `code_basis.py` and `legacy_code_basis.py` (Phase 3).
3. Stale mirrors under `Saved_Project_V156/` and the test fixtures (open PR #655).
