# My own checks

Run these yourself, without any assistant. Each check is a normal Python program with its own log. The same input gives the same result whoever starts it.

## Where to click

| Place | Button |
|---|---|
| Main GUI, input page | **My own checks (runs, walls, solver, braces, tests)** |
| Module 37 workbench | **My own checks** |
| OpenSeesPy Studio and Tcl-capable Studio | **My own checks** in the Direct OpenSeesPy panel |

All of them open tab 7 of the workflow window. Tick the checks, press **Start** and select a row to read its result. **Open log** shows the full output.

## From a terminal

Start in the repository folder, in the Python environment that holds OpenSeesPy.

```powershell
python 45_MY_OWN_CHECKS.py "D:\Thesis\M0" "D:\Thesis\M1"
```

```powershell
python 45_MY_OWN_CHECKS.py "D:\Thesis\M0" --checks RUN_HEALTH
```

```powershell
python 45_MY_OWN_CHECKS.py --checks CRACK_FRICTION WALL_SOLVER BRACES
```

```powershell
python 45_MY_OWN_CHECKS.py --checks TEST_SUITE
```

Without a model folder, only the checks that need no model run. Results go to `09_SOFTWARE_DIAGNOSTICS/My_Checks/<date>` in the first model, or in the current folder when no model is given. Use `--out` for another new folder.

## What each check tells you

| Key | Question | How to read it |
|---|---|---|
| `RUN_HEALTH` | Where does every saved NLTHA run stand? | See the states below. Reads files only, so it is safe while a run is going |
| `CODE_TABLE` | Do the saved results meet the NBC 105:2025 limits in the table? | `FAIL` and `REVIEW` rows need an engineer. It writes a `CODE_CHECK` table in each model |
| `RAYLEIGH` | Is the Rayleigh period right? | One line per direction with T1, 1.25 × empirical, the period used and the saved ESM period. Less than a minute per limit state. Opens as Excel with live formulas. See below |
| `CRACK_FRICTION` | Does wall shear jump when a crack opens? | A jump above zero over a strain of about 1e-14 is a break in the material law. No solver setting removes it |
| `WALL_STIFFNESS` | Does the wall stiffness match its force? | Percent of the error left after each Newton iteration. Near 0% is good. Near 100% means Newton hardly improves |
| `WALL_SOLVER` | Which solver order finishes nine wall panels? | Panels finished out of nine |
| `BRACES` | Does the steel brace have the right stiffness, yield and buckling force? | All tests must pass |
| `TEST_SUITE` | Does the software still behave as tested? | Failed tests are named. Takes several minutes in up to eight processes |

`DONE` means the program finished. It does not mean the answer is good, so read the result. `FAILED` means the program or a test failed.

## Check the Rayleigh period yourself

NBC 105:2025 §5.1.1, Eq. 5.1(1), printed p. 28 gives T1 = 2π √( Σ Wi di² / (g Σ Fi di) ). §5.1 on the same page takes the lesser of T1 and the amplified empirical period of §§5.1.2 and 5.1.3, printed pp. 29-30.

| Place | What to do |
|---|---|
| Main GUI, Module 37 and both Studios | **My own checks**, tick **Rayleigh period**, press **Start** |
| Main GUI, Module 37 and both Studios | **Run all checks**, tick **Rayleigh period, floor by floor** |
| NBC 105 §5 window, Periods tab | **Load floor table of a saved Rayleigh check…** for a hand check |
| Terminal | The command below |

```powershell
python -m components.nbc105.rayleigh_check "D:\Thesis\M0" "D:\Thesis\M1"
```

Results go to `09_SOFTWARE_DIAGNOSTICS/Rayleigh_Check/<date>_<state>` in each model. [Details](../source/components/nbc105/rayleigh_check.py.md)

## Start any analysis yourself

**Run all checks** is on the input page of the main GUI, in Module 37 and in the Direct OpenSeesPy panel of both Studios. Tick the stages, ULS, SLS or both, check the site values and press **Start**. It uses the 32 physical supports.

| Analysis | Stage in the window | `--stages` name |
|---|---|---|
| Gravity 1.0D + 1.0L | Gravity 1.0D + 1.0L | `GRAVITY` |
| NBC design load combinations with ESM and MRSM, ULS and SLS | NBC load combinations | `COMBINATIONS` |
| Seismic weight, period, base shear, storey forces, drift and P-Delta, ULS and SLS | ESM drift and P-Delta | `DRIFT` |
| Modes and mass participation | Modal | `MODAL` |
| Response spectrum, ULS and SLS | Response spectrum | `MRSM` |
| Beam, column, wall and coupling-beam steel | Reinforcement design | `DESIGN` |
| Linear time history | Linear time history | `LTHA` |
| Nonlinear dampers on an elastic tower | NLTHA, elastic tower + dampers | `NLTHA_TOWER` |
| Every member nonlinear, with dampers | NLTHA, nonlinear RC + dampers | `NLTHA_RC` |
| Results against the NBC 105:2025 limits | NBC 105 result check | `CHECK` |

```powershell
python -m components.model.run_all_checks "D:\Thesis\M6" --stages GRAVITY COMBINATIONS DRIFT MODAL MRSM DESIGN CHECK --states ULS SLS
```

## Run the full nonlinear M0 to M6 series yourself

Open **Run all checks**, press **Nonlinear M0–M6**, then **Set all M0–M6 nonlinear** and **Start**. The same tab 4, **Run damped NLTHA**, opens from the FVD window of the main GUI and both Studios. Link the M0–M6 folder in tab 2 first. With **Keep running when this window closes** ticked, the runs continue without the window. Each run needs about 2.5 GB of free memory, and the next one waits until that is free. **Parallel runs** can be set up to 7. More runs at once are slower each but finish the set sooner.

The same from a terminal, first as a list and then for real:

```powershell
python -m components.ui.studio_damped_nltha "D:\Thesis\Layouts" --dry-run
```

```powershell
python -m components.ui.studio_damped_nltha "D:\Thesis\Layouts" --orientation XY --workers 7
```

`--orientation XY` runs the first direction only. NBC 105:2025 §9.3.2.3(c), printed p. 47, asks for both. Leave the option out for both.

One layout and direction:

```powershell
python -m components.nonlinear_time_history.damped_outrigger "D:\Thesis\M6" --event Kobe --orientation XY --limit-state ULS --duration 0 --level NONLINEAR_RC --reinforcement DESIGNED --braces BUCKLING
```

The time step is 0.005 s unless you give `--dt`. The solver, tolerance, time step, fibres and mesh were chosen in the [speed and accuracy study](../validation/20261223_NLTHA_SPEED/README.md).

Seven full records, one for each layout, finished on 24 December 2026 in about 9.3 hours each, side by side. In them the rigid floor held the length of the beams, so they serve only for comparison. The present settings let cracked beams lengthen (`--beam-axial 1e-05`). A run can stop early. `RUN_HEALTH` shows how far each layout got.

## States of a run

| State | Meaning |
|---|---|
| `FULL RECORD` | Reached the end of the earthquake record. Check energy, reactions and drift before you use it |
| `SHORT TRIAL` | Reached the end of a short test. Not an earthquake result |
| `ADVANCING` | The process runs and steps are being accepted |
| `STUCK ON ONE STEP` | The process runs, but no step was accepted for at least 15 minutes and 20 times the usual step time |
| `STOPPED` | The run ended with a saved error |
| `ENDED EARLY` | The process is gone and nothing was saved at the end, for example after a restart or a manual stop |

## Find where a nonlinear run struggles

New `NONLINEAR_RC` runs write `Rejected_Steps.csv` in the inner run folder. Each row is one rejected attempt: the time, the step size, the method, the last change against the tolerance, the joint that moved most, its share of the total and the members at that joint. Many rows with the same joint point to a local cause. A small share means that many joints move together. Runs started with older code do not have this file.

## Find where a nonlinear run spends its time

New runs also write `Step_Performance.csv`, with the iterations, the solving time and the recording time of every accepted step. The run table shows the averages, for example "3.0 iterations per step on average, 4 at most". The Excel and Word reports show them for each 5 s of the record. Many iterations mean that the building is yielding or cracking there. Few iterations with long times mean that the computer is busy with something else.

## Run a layout with OpenSeesPy only

Every new nonlinear run also writes `Direct_OpenSeesPy_Model.py` into its folder `NONLINEAR_RC/XY` before the first earthquake step. It has each node, mesh shell, element, section, support, damper and load of that layout as a direct OpenSeesPy command, and needs no other file of this project.

```powershell
python Direct_OpenSeesPy_Model.py 0
```

This builds the model, applies gravity and prints the counts and the vertical reaction. Write `1.5` instead of `0` for the first 1.5 s, or leave the number out for the whole record. See the [script guide](../source/components/model/direct_script.py.md).

## Limits

- The wall and brace checks use single members. They do not prove that a building run is right.
- The wall panels use the PEER 2015/12 test materials of the project card, not your designed bars.
- No check here approves a design. A structural engineer must review the results.
