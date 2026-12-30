# Trial 1 damper checks

[Published calculations and measurements](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_T1/README.md) · [Studio guide](../../source/components/ui/damper_review.py.md) · [Earlier P36 study](../20261230_FVD_M246/README.md)

The common Trial 1 layouts share a reinforcement schedule. Keep original M5, B21, L5R40 and P36 evidence separate. This dated review binds completed short building histories to their source hashes. The independent full-record model uses elastic frame members and nonlinear dampers. No code here starts a building NLTHA, edits a case, changes a hold or activates a damper proposal.

| File | Role |
|---|---|
| [basis.py](basis.py) | Check the T1 layouts and prepared device cards. Solve gravity and 96 modes on isolated copies. |
| [motions.py](motions.py) | Verify the earthquake components. Test both orientations, three coefficients and three property factors. |
| [plate.py](plate.py) | Reconcile concurrent axial force, bending and shear at all 375 signed cuts across four Loma Prieta XY intervals. |
| [members.py](members.py) | Check M2 sources, member families, all available column-end samples and fixed-action alternatives. |
| [review_t1.py](review_t1.py) | Compare all 20 M2 devices with P36. Check 576 level results and 26 half-step level comparisons. |
| [workbook.mjs](workbook.mjs) | Create the seven-sheet workbook and check the formula results. |
| [note.py](note.py) | Create the dated Word note. |
| [verify.py](verify.py) | Check the public receipts, numeric values, sensitivities, Office files and coverage offline. |

## Reproduction

The public review can be verified without analysis inputs. Run from the checkout with Python 3.12 and openpyxl.

```powershell
python -B -X utf8 docs/validation/20261230_FVD_T1/verify.py
```

Rebuilding requires the original local T1 cases, engine, common run and design receipts, the verified P36 archive, the Study42 register and its scaled motions. Use a new destination, a single idle thread and the project Conda environment. Leave the original solver outputs intact. The installed engine must recognize OutriggerBeamsT1. The production Depth650 validator intentionally recognizes another study.

```powershell
$tools = 'docs/validation/20261230_FVD_T1'
$work = '../outputs/FVD_T1_reproduction'
$env:MKL_THREADING_LAYER = 'SEQUENTIAL'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
(Get-Process -Id $PID).PriorityClass = 'Idle'
foreach ($m in 'M2','M4','M6') {
    python -u -B -X utf8 "$tools/basis.py" $m $work
    if ($LASTEXITCODE) { throw "Check the $m modal basis" }
    python -u -B -X utf8 "$tools/motions.py" $m $work
    if ($LASTEXITCODE) { throw "Check the $m motion grid" }
    python -u -B -X utf8 "$tools/motions.py" $m $work --alternatives
    if ($LASTEXITCODE) { throw "Check the $m alternatives" }
}
python -B -X utf8 "$tools/plate.py" ../outputs "$work/Plate"
python -B -X utf8 "$tools/members.py" ../outputs "$work/MembersFinal"
python -B -X utf8 "$tools/review_t1.py" $work
python -B -X utf8 "$tools/verify.py" --work $work
python -B -X utf8 "$tools/note.py" $work
node "$tools/workbook.mjs" $work
```

The workbook uses the bundled artifact-tool runtime. The note uses python-docx. The staging verification precedes indexing. Published data preserve each separate scope. The peak times in Legs.csv use the interval clock. Add start_s for record time. The member and plate tables give original record times.

## Assumptions and limits

The [OpenSeesPy Maxwell material](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) places the spring and dashpot in series. The separate [modal kernel](../../../tools/kobe_recovery/layout_kernel.py) integrates modal coordinates and leg forces with 2.5% modal damping and α 0.4. The [stored terminal histories](../20261230_FVD_M246/TRIAL_DEVICES.md) include spring motion. Study margins and the provisional 3,000 kN and ±125 mm limits are specified by the [project sizing code](../../../components/sections/damper_sizing.py). No manufacturer rating or construction acceptance follows from these tests.

The T1 run uses the assigned 55 mm core plate at S1–5 and 36 mm above within 600 mm gross walls. P36 has a 36 mm plate throughout. Assume shared motion and ideal transfer at assigned nodes. Use net concrete and the recorded simultaneous split, which changes with location and time. Treat plate interaction, first yield and the alternative cage comparisons separately from numerical screens. The 70/60 plate changes and alternative column cages use fixed demands only. Retain the original 1e-7 tolerance and the unresolved device sign, member sampling and joint checks.

| Layout | Applied seismic gravity and support reaction (kN) | Relative equilibrium error (%) | Maximum modal residual | Modal mass X / Y (%) |
|---|---:|---:|---:|---:|
| M2 | 323,206.128142 | 7.64e-12 | 2.15e-10 | 95.34 / 93.14 |
| M4 | 323,531.841779 | 7.36e-12 | 2.61e-10 | 95.24 / 93.17 |
| M6 | 324,189.930737 | 7.36e-12 | 1.13e-7 | 94.90 / 93.22 |

Each gravity stage froze after ten steps with 32 physical supports, P-Delta and distributed source mass. Full dead plus live gravity is separate. The maximum acceptable relative modal residual in the [eigensolver](../../../components/shared/eigen_solver.py) is 1e-5. The full-record sizing runs use 0.0025 s subdivisions and critical checks use 0.00125 s. M6 level rows share the building drift and energy residual. Count them once per unique motion, orientation, coefficient and property multiplier.
