# ETABS EQX/EQY P-Delta case-contract definition

**Canonical source:** [`components/validation/eq_pdelta_case_contract.py`](../../../../components/validation/eq_pdelta_case_contract.py)

## Function and evidence boundary

Defines case-name matching, source selection and expected case evidence. Native ETABS tables may vary by CSI version, require validation of case/step/direction and source identity. Does not run ETABS or replace actual model results.

## Engineering acceptance

Source-file syntax and synthetic Python unit tests are separate from project-level ETABS↔OpenSees equivalence. Verification of the original EDB/Excel SHA, native 32-node support reactions, EQX/EQY/PDelta results, OpenSees solver convergence, and NBC 105:2025 acceptance remains **NOT VERIFIED** until original project evidence is generated and reviewed. Keep current filename schema and source code intact unless a complete tested migration is approved.

## Developer discipline

Read [canonical engineering rules](../../../../engineering/rules/CORE_RULES.md), current entry points and related tests before editing. Do not duplicate existing implementation, silently change physical loads or modify the original EDB. Record detailed run logs, source table names, units and files in one evidence folder. This guide documents current intended responsibility; it does **not** certify every branch or native case has been inspected.

## Signed static cases

Check the recorded native definitions independently of the [final combination schedule](etabs_wall_combinations.py.md#storey-13-etabs-correction-schedule). Validate each initial case from an unstressed state with nonlinear static P-Delta enabled. Use 1.2 for each verified dead pattern and 0.5 for Live in that initial case only. Apply the earthquake factors below to the corresponding NBC reference pattern.

| Initial case | Initial EQ factor | Dependent linear case | Only applied pattern | Linear factor |
|---|---:|---|---|---:|
| EQX+ P Delta Initial | +1.5 | EQX+ P-Delta | EQX | +1.0 |
| EQX- P Delta Initial | −1.5 | EQX- P Delta | EQX | −1.0 |
| EQY+ P Delta Initial | +1.5 | EQY+ P-Delta | EQY | +1.0 |
| EQY- P Delta Initial | −1.5 | EQY- P Delta | EQY | −1.0 |

Use the stiffness at the end of the corresponding initial case. Exclude its load effects from the dependent response. For each axis pass the independently verified expected initial case ID to `check_etabs_case_contract` with role `dependent_positive` or `dependent_negative`. The comparison of the supplied IDs alone cannot establish the actual stiffness source.

- BIS, *IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings*, first revision, §7.2(d), printed p. 7. The [project adoption and amendment tracker](../../../../LITERATURE/Codes_Standards/IS16700_2023_AMENDMENT_TRACKER.md) identifies the initial factors as base text pending reconciliation with Amendment No. 1 (2025). The signed linear cases implement the project's static method.
- BIS, *IS 13920:2016, Ductile Design and Detailing of Reinforced Concrete Structures Subjected to Seismic Forces — Code of Practice*, reaffirmed 2021, §11, printed pp. 17–18, addresses gravity-column displacement compatibility. The initial factors above come from IS 16700.
- Government of Nepal, DUDBC, *NBC 105:2025, Seismic Design of Buildings in Nepal*, §5.2 Table 5-1, p. 30, §§8.1.1.2–3 and 9.3.1.2–3, pp. 42 and 45. Apply the required gravity and P-Delta effects for time histories. [Verify state transfer](../../../../REVIEW_MAIN/00_MODEL/20261113_NBC_IS_INITIAL_PDELTA_CODE_HIERARCHY.md) before applying acceleration histories to avoid carrying a second static earthquake action. No figures or DOIs are used for these provisions.

**Single-source IS 16700 factors (2026-12-19).** The IS 16700:2023 §7.2(d) initial P-Delta factors (1.2 DL, 0.5 IL, 1.5 EL/WL; printed p. 7) are read from `IS16700_INITIAL_PDELTA_FACTORS` in [components/model/analysis_basis.py](../../../../components/model/analysis_basis.py) instead of being typed here; names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

