# EQX/EQY initial P-Delta tangent evidence

**Canonical source:** [`components/model/eq_pdelta_initial_tangent.py`](../../../../components/model/eq_pdelta_initial_tangent.py)

## Function and evidence boundary

Reviews initial nonlinear P-Delta state and whether dependent seismic cases use the expected effective tangent. Distinguish initial combination from signed EQ load application. Observe true ETABS and OpenSees source-matched load cases; do not infer code acceptance from one solver flag.

## Engineering acceptance

Source-file syntax and synthetic Python unit tests are separate from project-level ETABS↔OpenSees equivalence. Verification of the original EDB/Excel SHA, native 32-node support reactions, EQX/EQY/PDelta results, OpenSees solver convergence, and NBC 105:2025 acceptance remains **NOT VERIFIED** until original project evidence is generated and reviewed. Keep current filename schema and source code intact unless a complete tested migration is approved.

## Developer discipline

Read [canonical engineering rules](../../../../engineering/rules/CORE_RULES.md), current entry points and related tests before editing. Do not duplicate existing implementation, silently change physical loads or modify the original EDB. Record detailed run logs, source table names, units and files in one evidence folder. This guide documents current intended responsibility; it does **not** certify every branch or native case has been inspected.

**Single-source IS 16700 factors (2026-12-19).** The IS 16700:2023 §7.2(d) initial P-Delta factors (1.2 DL, 0.5 IL, 1.5 EL/WL; printed p. 7) are read from `IS16700_INITIAL_PDELTA_FACTORS` in [components/model/analysis_basis.py](../../../../components/model/analysis_basis.py) instead of being typed here; names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

