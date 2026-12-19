# constants.py — source documentation

**Python source:** [components/nbc105/constants.py](../../../../components/nbc105/constants.py)
**Git baseline content SHA:** NEW (added 2026-11-21; not in the baseline)
**Subsystem:** NBC 105:2025 clause modules
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Single definition of the gravity acceleration used where a weight is converted to a mass or a mass to a weight and where an Acc(g) record or a Cd(T) ordinate in g is converted to m/s^2: `GRAVITY_M_S2 = 9.81` m/s^2, the value printed in the NBC 105:2025 notation list (printed p. 7, "g ... to be taken as 9.81 m/s^2"; USER_DECLARED 2026-11-21). `NBC_NOTATION_GRAVITY_M_S2 = 9.81` is the printed value and equals it. `SUPERSEDED_GRAVITY_M_S2 = 9.80665` is the earlier same-day decision (standard gravity), superseded and kept only so that results saved with it are recognised and rejected on import; no calculation uses it. `PRINTED_PAGE_OFFSET = 21` is the PDF-page offset for printed pages up to 26 only (PDF page = printed page + 21); from printed p. 27 on the offset is 23 because the Figure 4-3 page and a duplicate page numbered 26 intervene, so verify the foot number of each page. The numeric effect of restoring 9.81 relative to the superseded value is recorded once, in [project declarations](../../../nbc105/PROJECT_DECLARATIONS.md) section 3.

Routed through `GRAVITY_M_S2`: Eq. 5.1(1) in `components/modal/rayleigh.py` and `components/nbc105/clause_05_dynamic_characteristics.py` (`rayleigh_period_s`), `components/modal/rayleigh_ledger_audit.py`, `components/modal/rayleigh_mass_audit.py`, the weight-to-mass conversion in `components/model/assembly.py`, `components/sections/area_elements.py`, `components/gravity/load_path_formulas.py`, the mass-to-weight conversion in `components/validation/irregularity_review.py`, the Acc(g) to m/s^2 conversions in the time-history and response-spectrum code, and `tools/etabs_period_review/reconcile.py`. The three single-file Verification Studio tools carry a standalone 9.81 literal pinned equal to the constant by test.

**Printed NBC factors, single definition (Phase 2, 2026-12-19).** Every module derives its copy from these four maps instead of retyping the numbers. Each value has a line-by-line locator in [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv) (code, edition, SHA256 of the PDF read, clause, table, printed page and PDF page):

| Constant | Values | NBC 105:2025 location | Locator IDs |
|---|---|---|---|
| `NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS` | dead 1.0, storage_live 0.6, other_live 0.3, roof_live 0.0 ("Nil") | §5.2 Table 5-1, printed p. 30 (PDF p. 53) | `NBC-5.2-DEAD`, `NBC-5.2-T5.1-STORAGE/OTHER/ROOF` |
| `NBC105_3_6_LAMBDA` | storage 0.6, other 0.3 (no roof category printed) | §3.6 lambda, printed p. 20 (PDF p. 41) | `NBC-3.6-LAMBDA-STORAGE/OTHER` |
| `NBC105_3_6_2_ORTHOGONAL_FRACTION` | 0.3 | §3.6.2, printed p. 20 (PDF p. 41) | `NBC-3.6.2-ORTHO-FRACTION` |
| `NBC105_3_6_1_COMBINATIONS` | gravity (DL 1.2, LL 1.5); gravity_with_S (DL 1.2, LL 0.5, S 1.0); seismic (DL 1.0, E 1.0; LL is lambda); overturning (DL 0.9, E 1.0) | §3.6.1 Eq. 3.6(1), printed p. 19 (PDF p. 40); repeated in §3.6.2 Eq. 3.6(2), printed p. 20 | `NBC-3.6.1-C1-DL` … `NBC-3.6.1-C4-E` |
| `NBC105_3_6_1_S_MULTIPLIERS` | snow 1.2, static_liquid 1.2, earth_pressure 1.5 | where-block of Eq. 3.6(1): snow printed p. 19, liquid and earth printed p. 20 | `NBC-3.6.1-S-SNOW/LIQUID/EARTH` |
| `NBC105_TABLE_3_1_FLEXURAL` | (ultimate, serviceability): beam (0.35, 0.70), column (0.70, 0.90), wall_cracked (0.50, 0.70), wall_uncracked (0.80, 0.90), masonry_wall (0.45, 0.60), flat_slab (0.25, 0.50) | §3.4 Table 3-1, printed p. 19 (PDF p. 40) | `NBC-T3.1-*-ULT/SERV` |

Table 5-1 factors are the seismic-weight purpose only and never the full-gravity 1.0D + 1.0L case (READ-FIRST contract; `GRAVITY_ONLY_FACTORS` stays in `components/model/load_case_purpose.py`). Derived copies, with public names and keys unchanged: `load_case_purpose.SEISMIC_FACTORS`; `load_accounting.SEISMIC_MASS_FACTOR` and `LIVE_LOAD_COMBINATION_FACTOR`; `clause_03_scope_of_analysis.CRACKED_FLEXURAL_FACTORS` and `LIVE_COMBINATION_FACTORS`; `clause_05_dynamic_characteristics.LIVE_LOAD_FACTORS`; `analysis_basis.NBC105_FLEXURAL_MODIFIERS`; in `equivalent_static/code_basis.py` and `legacy_code_basis.py` `NBC105_LOAD_FACTORS` (lambda and orthogonal entries), `LIVE_LOAD_FACTORS`, `CRACKED_STIFFNESS_MODIFIERS`, `EARTHQUAKE_MASS_SOURCE` and `NBC105_ESM_TABLE5_1_FACTORS`; the lambda and orthogonal 0.3 in `clause_03_scope_of_analysis.load_combination_coefficients`/`vertical_seismic_combination` and `validation/design_checks.combinations`; the §3.6.1 combination coefficients and S multipliers in `load_accounting.NBC105_COMBINATIONS` and `factored_component_loads`, `code_basis`/`legacy_code_basis.NBC105_LOAD_FACTORS`, `clause_03_scope_of_analysis.load_combination_coefficients` (LSM rows; the §3.7 WSM rows keep their own values) and `validation/design_checks.combinations`; and the inline seismic-weight sums in `code_basis`/`legacy_code_basis.calculate_esm`, `calculation_and_gui` (CSV row), `modal/rayleigh.py`, `modal/rayleigh_mass_audit.py`, `model/assembly.py` (three sums), `nbc105/linear_foundation_combinations.py`, `sections/fvd_outrigger_integration.py` and `validation/etabs_lot_consistency.py`. The module stays a leaf (imports nothing). `tests/test_nbc105_factor_single_source.py` checks the constants against the registry, every copy against the constants, and fails if an active file retypes a factor map, an inline `0.6*storage`/`0.3*other` or a `.6 if storage else .3` choice.

## Source, inputs, units
m/s^2 and dimensionless page offset. No inputs.

## Outputs and failure conditions
Module-level constants only. `tests/test_nbc105_constants.py` pins the values, scans the weight/mass files for a numeric gravity literal and fails on any literal of the superseded value (9.80665 or 9806.65) in `components/` or `tools/` outside `constants.py`; see [project declarations](../../../nbc105/PROJECT_DECLARATIONS.md) section 3.

## Research and standards
NBC 105:2025 notation list, printed p. 7. See the [clause 5 compliance matrix](../../../nbc105/clause_05_dynamic_characteristics_matrix.md).

## Regression acceptance
`python -m pytest tests/test_nbc105_constants.py -q` and `python tests/verify_ref_tags.py`. Unit tests only; no native ETABS/OpenSees run. See [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
