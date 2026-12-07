# steel_calibration_gui.py — source documentation

**Python source:** [components/validation/steel_calibration_gui.py](../../../../components/validation/steel_calibration_gui.py)
**Git baseline content SHA:** bef4d6387b108a49c104c28d221a378b4db76891
**Subsystem:** Code criteria, benchmark comparison and experimental evidence
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the validation implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R04 R05 R10 R12 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-12-05 — Module 08 run and display integrity

The launcher delegates to this existing owner and the isolated Calibration_Steel02/01_CALIBRATE_STEEL02.py child. A fresh microsecond-named directory and exclusive log protect previous results. Thread-start failure restores the run button. The result loader rejects incomplete/nonfinite histories, incorrect sample split/order and unsuccessful optimizer reports before drawing plots. The child publishes its report last. The original bundled result remains inspectable. Actual Windows Tk execution and process cancellation on close are not yet verified; the worker still schedules callbacks through Tk and the log is streamed. See [calibration basis](../../../../Calibration_Steel02/README.md).

## Registered output verification

The workbench verifies registered files before updating plots and parses
the comparison CSV from the checked bytes. The status identifies historical
runs without artifact hashes. Linked targets and absent or changed registered
files are refused during load.
[Saved result contract](steel_calibration_results.py.md)
