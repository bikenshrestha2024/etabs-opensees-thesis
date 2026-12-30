# Damper sizing and record checks

[Decision and tables](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_M246/README.md) and [Studio tab](../../source/components/ui/damper_review.py.md).

Use one coefficient on all 80 active devices. Keep the common T1 models and the independent M5 B21 model separate. T1 uses 950 × 1150 mm receivers and 406.4 × 20 mm retained tubes. The 21 mm trial has no damper. No input edits, queue changes or full nonlinear launches occur in this workflow.

| Module | Purpose |
|---|---|
| [replay.py](replay.py) | Read signed P36 terminal motions. Apply them to independent OpenSeesPy Maxwell testers and compute simultaneous apex resultants. |
| [sensitivity.py](sensitivity.py) | Vary Cd at fixed end motion and keep M6 full axial stiffness controls separate. |
| [full_motion.py](full_motion.py) | Verify the 864 damped rows in the P36 sizing workbook. Refine critical records and both Kocaeli orientations using saved P36 modes. |
| [trial_devices.py](trial_devices.py) | [Read a common prefix safely](TRIAL_DEVICES.md) and reconcile terminal work with both energy ledgers. |
| [ifc_check.py](ifc_check.py) | Match the 188 installed links, retained steel and other assignments in the six Studio projects and three archived IFCs. |
| [review.py](review.py) | Join distinct test identities, timing, measured device peaks, current sizes and method-specific member summaries. |
| [note.py](note.py) | Build the two-page Word note for this dated snapshot. |
| [workbook.mjs](workbook.mjs) | Build the seven-sheet Excel comparison and reconcile inputs and formulas. |
| [verify.py](verify.py) | Check the public report offline against its index, reference tables, workbook, Word file, motions and time histories. |

## Evidence

The [OpenSees Maxwell material](https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material) places a linear spring and nonlinear dashpot in series. The [OpenSeesPy element recorder](https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html) supports time-stamped element-specific responses. The existing accepted-step recorder provides the required force, terminal displacement and velocity. No recorder or time-step change was made to any live job.

The material test uses OpenSeesPy 3.8.0. An unforced scalar oscillator advances the material clock by each actual accepted time increment. It supplies no device motion. Fresh uniaxial testers receive the stored displacement and velocity. The error is the largest absolute difference from the signed basic force at any recorded step. Same-material replay checks consistency only. It cannot establish that the model represents a physical product.

The displacement estimate is the change in terminal movement less the simultaneous change in F/K. The independent velocity integral uses sign(F) × (|F|/Cd)^(1/α). Across 1,282,460 leg states the maximum discrepancy is 0.00069 mm. Trapezoidal integration of force against terminal motion, less the spring energy change and estimated dashpot work, closes within 0.0053 kJ per interval and leg. Keep the original recorder sign status. The [Review 46 geometry audit](../20261230_REVIEW46/Devices/README.md) verifies opposite 3.0 m projections and a 3.8 m rise. The horizontal and vertical apex magnitudes use the simultaneous force difference and sum respectively, each multiplied by its directional cosine.

Two identical copies of the Depth650 sizing workbook had SHA-256 `52c65446eecae178cf957d3f0503f6fdd5cfcd2085cec65210f60f09f3268b2b`. They count once. Each layout and coefficient has 8 motion pairs × 2 directions × 3 property multipliers. The full-motion check reuses the saved P36 gravity and 96 modes, 2.5% damping and elastic members. Its time step drops from 0.0025 s to 0.00125 s. Its stroke is dashpot motion. The short-window check uses the terminal travel convention of Review 46. The [project limits and margins](../../source/components/sections/damper_sizing.py.md) are numerical assumptions. No resistance rating comes from the replay.

The T1 layout cards are inactive proposals without a completed T1 sizing grid. Do not transfer the P36 grid or override a production control. The independently prepared short-window tests carry their own inputs, motion digests, common cages and assignments. Compare the same event, orientation, part and interval with the matched model. M2 Loma Prieta XY has 1,859 saved states through 4.55 s, against 1,855 P36 states. Preserve the two clocks. Use the direct solver receipts for eventual completion.

## Reproduction

Run from the checkout. The public verification uses Python 3.12 with openpyxl.

```powershell
python -B docs/validation/20261230_FVD_M246/verify.py
python -B -m components.ui.trial_runs ../outputs --gui --dampers
```

Raw replay requires the original finished archives, local prepared trial identities, condition of the recorded queue and the same motions. Use a fresh directory, one idle thread, and the project Conda environment. The snapshot assembler checks the published cohort explicitly. A new interval or changed assignment requires a separate version. No command below controls the live queue.

```powershell
$tools = "docs/validation/20261230_FVD_M246"
$work = "../outputs/FVD_reproduction"
python -B "$tools/replay.py" "$work/Native"
python -B "$tools/sensitivity.py" $work
python -B "$tools/sensitivity.py" $work --drift-choice
python -B "$tools/full_motion.py" $work
python -B "$tools/review.py" "$work/Review" 4.55
python -B "$tools/note.py" $work
node "$tools/workbook.mjs" $work
```

The workbook builder uses the bundled artifact tool. The Word builder uses python-docx. The public assignments table omits the two internal end-node columns. Indexed files contain peak data, identities and measurements. Existing archives retain the large raw histories.
