# Resume the offline layout study

This controller runs one foreground Python process on an idle machine. The study screens gravity-loaded elastic structural modes with nonlinear Maxwell links. Results are diagnostic. They cannot certify full nonlinear building response, device capacity or engineering acceptance.

## Short Windows session

Start in a PowerShell window at the portable repository root using the prepared Python 3.12 environment. In the example, `$workspace` is the private One_Metre path and `$python` is the absolute path of that environment’s Python executable. Keep the private gravity audit, local helpers, registered waveforms and project runtime available. No connection to an active Direct worker is needed.

```powershell
$env:PYTHONPATH = (Get-Location).Path
Set-Location -LiteralPath $workspace
& $python -B -u -m tools.kobe_recovery.layout_batch --kobe-only --limit 2 --hours 0.5
```

Resume from the same window with either a time budget or the complete suite.

```powershell
& $python -B -u -m tools.kobe_recovery.layout_batch --hours 1
& $python -B -u -m tools.kobe_recovery.layout_batch
```

Choose one command per session. No background process, scheduled task or automatic restart is installed. The default root is `One_Metre/Layouts_Study`. An alternate `--root` must also be a direct child of One_Metre so the report can locate the adjacent `Edge_Beams` inputs. Use `--records` to point to another copy of the registered matched record directory. The default is `Input_Records_V141` in the repository.

## Job order and limits

1. Verify all eight record pairs using the suite reader. Process Kobe XY and YX consecutively for each layout from M0 through M6. Then process the other events in register order for both orientations. Gorkha and Loma Prieta retain their sensitivity-only designations.
2. Prepare each missing [basis](layout_basis.py) once on first use. Only this stage builds a fresh OpenSees model. The [nominal screen](layout_screen.py) and [alternate sizing check](layout_sizing.py) use its 96 modes. The controller sets numerical thread limits before importing the integration kernel.
3. One new case is one layout, event and orientation completed in this session. M2, M4 and M6 require both the nominal and alternate checks. Completing a missing alternate counts once. An existing complete case is verified and does not consume `--limit`. Basis generation is outside the case count.
4. `--hours` is a positive elapsed-time budget from suite verification. It is checked before starting each basis, screen, alternate check and final report. A job already running may finish after the budget. Resume with the same root to finish a partially covered case.
5. Only a full traversal with all 112 nominal and 48 alternate receipts calls [the report publisher](layout_report.py) in process. It rechecks results and refreshes the study reports. Kobe-only sessions never publish the suite.

## Integrity and recovery

The operating system holds a lock on `.layout_batch.lock` in One_Metre for the session. Its file can remain after exit. A second batch in that workspace fails while the lock is held. Independent scripts do not acquire this lock. Avoid concurrent manual extraction or screening and leave existing building workers alone.

Existing bases must match the five-state gravity audit, model and configuration hashes in both source and staged copies, support transfer, device plan, frozen seismic preload and modal artifact checks. The original extractor digest recorded in `PILOT` remains recognized across formatting changes. The model and input checks still apply. Nominal and alternate API calls verify saved identities and output hashes before reuse. A mismatch stops the session. Preserve the affected study and use a separate root for changed inputs.

A missing basis is built inside a unique `Bases/pending_*` directory and checked before a same-filesystem rename. A failed or interrupted staging directory is retained for review and ignored on resume. Existing final directories are never silently replaced. The screen and sizing writers likewise promote completed results from temporary directories. A new session starts any unfinished job from its inputs.

Run `python -B -m pytest -p no:cacheprovider -q tests/test_layout_batch.py` at the repository root for scripted work-unit tests. These cover quotas, verified reuse, interruption, conflicting starts, stale gravity inputs and publication. They launch no native analysis.

## Windows numerical runtime

The batch selects sequential MKL before importing NumPy. Use the same setting for an isolated report or tests in the native Conda environment. Set `$env:MKL_THREADING_LAYER = "SEQUENTIAL"` before starting Python. A mixed-process test importing the native runtime first reproduced an abort in SciPy dense output. The independent reference test now runs in a fresh process. The desktop reads published data without loading these solvers.
