# 13 — MRSM response spectrum analysis

**Current launcher:** [`23_RESPONSE_SPECTRUM.py`](../../23_RESPONSE_SPECTRUM.py)  
**Historical command:** `python tools/run_workflow.py 06_RESPONSE_SPECTRUM.py` (compatibility dispatcher).

## Goal
MRSM response spectrum analysis. Run from the complete repository with a compatible Windows Python/OpenSeesPy environment. This entry point retains the original launcher's numerical implementation unchanged.

## Input checklist
Confirm the current export folder, validated geometry and section mapping, gravity and mass data, analysis units, selected material cards, and output destination as applicable to this subprogram. Do not mix old saved V156 exports with source modules from the new checkout.

## Execution
In Spyder open `23_RESPONSE_SPECTRUM.py` and run. Alternatively from the repository root invoke `python 23_RESPONSE_SPECTRUM.py`. If the script requires arguments (particularly the two diagnostic scripts), inspect the Python source usage and supply an appropriate export or failed-run folder.

## Validation and results
Review the program's actual run logs, input assumptions, generated files and solver status before interpreting engineering output. Material examples and smoke tests are not experimental calibration, and an incomplete nonlinear earthquake history must not be ranked. The building transient first-step failure remains unresolved.

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## 2026-12-05 — Module 23 saved response integrity

The six-case saved-output gate now recomputes the required force scale from its stored ESM reference and raw MRSM base shear through the existing Clause 7 owner, and checks it against the recorded scale (relative tolerance 1e-6, absolute tolerance 1e-9; software consistency tolerances, not NBC acceptance limits). The independent raw-times-scale check remains. A required story identifier, shear, displacement or drift cannot be null or Boolean. Valid results, legacy optional fields, source SHA checks, runtime mass/support selection and six-case requirements remain unchanged. No change to the numerical solution, missing-mass gate, modal ordinates, damping, force combination, ULS drift amplification or displacement scaling. A saved-file consistency pass does not establish physical validity or code acceptance.
