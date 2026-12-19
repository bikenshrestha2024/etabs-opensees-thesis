# Source guide — load_case_purpose.py

**What:** audit the declared purpose and individual load factors of gravity comparison and seismic mass/preload configurations.

**When:** on ETABS export review, model assembly, gravity case comparison, linear or nonlinear seismic analysis, and any changed occupancy load category.

**Why:** the gravity-only 100% dead + 100% all live (including roof live) and NBC 105:2025 seismic weight are intentionally different; mixing reactions is not an equivalence test.

**How:** `audit_load_case_purpose(profile, gravity_factors, mass_factors, category_overrides, present_patterns)` returns structured audit status, applied/expected pattern factors and explicit missing/mismatch flags. `classify_load_pattern` provides conservative name-based guesses, never auto-modifies material/load/mass.

**Where:** source `components/model/load_case_purpose.py`; integration `components/model/assembly.py::apply_gravity_profile`; review `07_REVIEW_MAIN/NBC105_2025_LOAD_CASE_PURPOSE_GUIDE.md`.

**Which:** named ETABS load patterns, user-reviewed categories (DEAD / STORAGE_LIVE / OTHER_LIVE / ROOF_LIVE), gravity and seismic mass factor maps; official NBC 105:2025 §5.2 Table 5-1 p. 30.

**Who:** project engineer identifies live category/occupancy; independent reviewer confirms code applicability; software maintainer validates that no physical model is silently changed.

**Tests:** `tests/test_nbc105_load_case_purpose.py`. **Limitation:** label/factor validation only, not physical mass reconciliation, P-Delta, ETABS equivalence or code acceptance. Cite official [DUDBC document](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf).

## 2026-11-12 — incomplete source-pattern fail-closed fix

**What:** a factor check with no available source load patterns is `REVIEW_REQUIRED`, not `MATCHES_DECLARED_PURPOSE_FOR_CLASSIFIED_PATTERNS`. A Boolean `True` or `False` is not a valid factor despite Python's Boolean/int subtype behavior.

**Why:** source conversion and factor dictionaries can both be empty during an incomplete export. Without this guard, a zero-row audit could falsely report success. The audit remains read-only: never invent source loads, patterns or coefficients.

**When:** configured seismic or full-gravity profile inspection. **How:** emit `NO_LOAD_PATTERNS_TO_AUDIT` or `EMPTY_SOURCE_PATTERN_SET` in the source report; reject Boolean factors explicitly. **Where:** `components/model/load_case_purpose.py`; tests `tests/test_nbc105_load_case_purpose.py`. **Which:** actual source-pattern set and factor maps. **Who:** researcher classifies occupancy; structural reviewer validates NBC factor purposes; maintainer checks software.

**Limitations:** this checks category/factor completeness only. It does not prove ETABS input identity, seismic mass distribution or that gravity preload factors are identical to NBC seismic-weight coefficients for every nonlinear method.

## Production seismic firewall (2026-11-30)
Explicit SEISMIC_SOURCE checks source gravity and mass factors, serialized six-component gravity vectors, per-pattern totals, total load and nodal masses against raw source patterns. ESM structural response, modal, MRSM, LTH and NLTHA drivers select this profile and reject stale runtime evidence. Legacy AS_CONFIGURED remains diagnostic. Rebuild old runtime exports before seismic execution. Full gravity comparison remains 1.0 for every assigned dead and live pattern including roof live. Separate signed initial P-Delta cases remain unchanged. Native ETABS mass-matrix equivalence is not established.

## Independent ESM category binding (2026-11-30)
Storage/warehouse/stock labels no longer override explicit permanent-load words; mixed dead/live or unrelated action names require source review. `seismic_story_load_column` checks a source category against its Table 5-1 coefficient before the ESM ledger is written. Explicit reviewed categories remain supported. This is a software classification check, not proof of actual occupancy or native mass equivalence.

**Single-source NBC factors (2026-12-19).** The NBC 105:2025 factors this module uses (Table 5-1 seismic weight, §3.6 lambda, §3.6.2 orthogonal 0.3 and Table 3-1, as applicable) are imported from [components/nbc105/constants.py](../../../../components/nbc105/constants.py) instead of being typed here; public names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

