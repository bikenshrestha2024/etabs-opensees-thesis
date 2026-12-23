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
| `CRACK_FRICTION` | Does wall shear jump when a crack opens? | A jump above zero over a strain of about 1e-14 is a break in the material law. No solver setting removes it |
| `WALL_STIFFNESS` | Does the wall stiffness match its force? | Percent of the error left after each Newton iteration. Near 0% is good. Near 100% means Newton hardly improves |
| `WALL_SOLVER` | Which solver order finishes nine wall panels? | Panels finished out of nine |
| `BRACES` | Does the steel brace have the right stiffness, yield and buckling force? | All tests must pass |
| `TEST_SUITE` | Does the software still behave as tested? | Failed tests are named. Takes several minutes in up to eight processes |

`DONE` means the program finished. It does not mean the answer is good, so read the result. `FAILED` means the program or a test failed.

## Run the full nonlinear M0 to M6 series yourself

Open tab 4, **Run damped NLTHA**, from the main GUI or either Studio. Link the M0–M6 folder in tab 2, press **Set all M0–M6 nonlinear**, then **Start**. Keep the window open, since waiting runs start from it. Each run needs about 6 GB of free memory.

The same from a terminal, for one layout and direction:

```powershell
python -m components.nonlinear_time_history.damped_outrigger "D:\Thesis\M6" --event Kobe --orientation XY --limit-state ULS --duration 0 --level NONLINEAR_RC --reinforcement DESIGNED --braces BUCKLING
```

No full nonlinear record had finished on 23 December 2026. A run can stop early. `RUN_HEALTH` shows how far each layout got.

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

## Limits

- The wall and brace checks use single members. They do not prove that a building run is right.
- The wall panels use the PEER 2015/12 test materials of the project card, not your designed bars.
- No check here approves a design. A structural engineer must review the results.
