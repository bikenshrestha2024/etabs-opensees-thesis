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

For a run in `05_MRSM/RUNS`, either the run folder or its `02_RESULTS` folder selects the same saved responses. Workbook and plot export writes to `02_RESULTS`. Full and organized review snapshots go under `06_REVIEW`, and their upload ZIPs go under `07_EXPORT_ZIP`. If the selected run has no response JSON, the report remains empty. A stage-level selection still browses saved runs. [Saved MRSM report guide](../source/components/response_spectrum/reports.py.md)

The historical V143 comparison figure has a read-only integrity audit and a managed copy route. Use Module 23's saved results action for new plots from a current, source-matched MRSM run. [Historical figure audit](../source/tools/audit_mrsm_reference_archive.py.md)

The V132 worked example audit indexes the saved ULS and SLS modal caches and six MRSM cases per state. It can copy the historical artifacts into the standard diagnostics layout, including the ESM reference comparison and its applicability warning. [V132 worked example audit](../source/tools/audit_worked_example_archive.py.md)

The V134 archive audit reconciles both saved MRSM workbooks and the comparison of 12 saved base shears with V132. Its optional managed copies remain source-only diagnostic evidence. [V134 archive audit](../source/tools/audit_v134_worked_example_archive.py.md)

[Complete run order](00_PROGRAM_INDEX.md) · [Modeling basis](../../Research_Components/02_MODELLING_BASIS.md)


## 2026-12-05 — Module 23 saved response integrity

The six-case saved-output gate now recomputes the required force scale from its stored ESM reference and raw MRSM base shear through the existing Clause 7 owner, and checks it against the recorded scale (relative tolerance 1e-6, absolute tolerance 1e-9; software consistency tolerances, not NBC acceptance limits). The independent raw-times-scale check remains. A required story identifier, shear, displacement or drift cannot be null or Boolean. Valid results, legacy optional fields, source SHA checks, runtime mass/support selection and six-case requirements remain unchanged. No change to the numerical solution, missing-mass gate, modal ordinates, damping, force combination, ULS drift amplification or displacement scaling. A saved-file consistency pass does not establish physical validity or code acceptance.

## 2026-12-05 — explicit adopted-period evidence refresh

The MRSM window displays the last source lookup note through a Tk StringVar and provides a period-only refresh action. Both state changes and explicit refresh use the existing source-state guard, import and `mrsm_period_defaults` owner. Explicit refresh retains other manual inputs; a failed lookup clears the stale T1 fields and reports the cause. The lookup label does not certify manual period edits. No change to the NBC period equation, source eligibility, allowable fallback reference, solver or mass/support settings. Native GUI interaction remains unverified. Local Python 3.13 isolated replay of the transcribed exact callback: baseline four tests, one pass, one failure, two errors; proposed four passed. The production tests extract the actual callback and add a source-state mismatch check. CI pending at creation.

## 2026-12-21 — member axial, shear, torsion and moment (SFD/BMD) per MRSM case

Each MRSM case now writes `<state>_<case>_Member_Actions.csv`, `<state>_<case>_Member_Action_Peaks.csv` and
`<state>_<case>_Member_Actions_Index.json` in `02_RESULTS`, where both OpenSees Studio editions already list them. The
local end forces are recovered mode by mode, turned into N, Vy, Vz, T, My, Mz at five stations, combined by CQC and
multiplied by the NBC §7.5 force scale, as are support reactions and storey shears. Displacement, drift and
diaphragm rotation retain their own response basis. Each member value is an independent positive envelope.
[Studio ESM and MRSM results](OPENSEES_STUDIO.md#nbc-equivalent-static-and-response-spectrum)

 The existing global
`Element_Force_Envelopes_V132.csv` is unchanged. Measured on the V156 scratch copy (ULS X, centred): 3,862 frames,
largest end-equilibrium residual 3.4e-13. [Member actions guide](../source/components/shared/member_actions.py.md)

## 2026-12-21 — wall and slab shell forces; wall stiffness basis in the result

Each MRSM case also writes `<state>_<axis>_<E0|Eplus|Eminus>_Shell_Actions.csv` and `..._Shell_Actions_Index.json`:
the CQC envelope of each shell resultant (Nxx, Nyy, Nxy, Mxx, Myy, Mxy, Vxz, Vyz), with the NBC 105:2025 §7.5 force
scale. `MRSM_Results` now records `wall_flexural_stiffness_basis` and `wall_stiffness_factor`, and its
`stiffness_review` names the Table 3-1 wall basis used (or says gross).

Cracked-wall MRSM results (X and Y, ±5% eccentricity) and the beam torsion check:
`docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md`.

## 2026-12-22 — component demands and load transfer per MRSM case

Each case also writes `<state>_<case>_<table>.csv` with the CQC envelope of the storey cuts, diaphragm transfer, wall piers,
coupling beams, braces, floor load path and joint transfer (forces × the §7.5 scale), the index JSON and
`<state>_<case>_Modal_Component_Values.npz` with the signed value of every mode, for combining actions that act together.
[Component transfer guide](../source/components/shared/component_transfer.py.md)

Each mode is now recovered once per direction and shared by the three eccentricity cases. Six V156 cases take about 2.4 min
instead of 11 min with the same results: [speed, tolerance and number of modes](../validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md).
