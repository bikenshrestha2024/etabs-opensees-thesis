# Headless NLTHA run configurations

| Configuration | Use |
| --- | --- |
| [Kobe exploratory full record](RunConfig_KOBE_FULL_EXPLORATORY_NLWALLS_20261202.json) | Uses the bundled exploratory X/Y records from the repository root. Both orientations, nonlinear walls and the PEER 2015/12 research settings are configured. |
| [Kobe Soil C gated full record](RunConfig_KOBE_FULL_SOILC_GATED_UNTESTED_20261202.json) | Fill `x_path` and `y_path` with the registered, hash-matched Kobe files. The gated run requires local source evidence and remains unverified. |
| [Historical CLEARBEAM configuration](RunConfig_CLEARBEAM_relaxed.json) | Records the original Windows paths and exploratory tolerance for the earlier run. Keep this file as a reference and start from a full-record template for a new run. |

Copy the template to a local file and set `model_folder` to the verified rebuild for the chosen case. Run the commands from the repository root so the bundled record paths resolve. Omitting `duration_s` requests the full record. Set a short duration on a separate copy to measure time per step before planning a full run. [Kobe runbook and diagnostic evidence](../../docs/validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md)

```text
python tools/run_nltha_headless.py preflight "<model-folder>"
python tools/run_nltha_headless.py plan "<config>" --seconds-per-step <measured> --gravity-seconds <measured>
python tools/run_nltha_headless.py run "<config>" --output-root "<existing-export-root>" --seconds-per-step <measured>
```

## Output and run identity

With `--output-root`, the runner creates `09_SOFTWARE_DIAGNOSTICS/RUNS/<state>/HEADLESS_NLTHA/<run-id>/` under the selected owner. This CLI option takes precedence over `output_dir` in the copied config. The runner prints the allocated path at startup and after the call records `managed_run` in its JSON receipt. Each attempt, including a retry, gets a new directory.

| Saved evidence | Managed path |
| --- | --- |
| Run ID, model hash, solver and acceptance status | `00_INPUT_SOURCE/CASE_MANIFEST.json` |
| Wrapper receipt and input config hash | `02_RESULTS/Run_Manifest.json` |
| Orientation histories, summaries, plots and failure evidence | Under `02_RESULTS`, in the exploratory runner's saved layout |

The wrapper records partial trials, solver-only completion, failures and interruptions in the case manifest. A call without a matching set of per-orientation completion gates remains `INCOMPLETE`. The headless templates are exploratory, with engineering acceptance recorded separately as `NOT_VERIFIED`. [Headless runner guide](../../docs/source/tools/run_nltha_headless.py.md) · [Output audits](../../docs/OUTPUT_FOLDER_STANDARD.md#choose-an-audit)

For a standalone run, omit `--output-root` and replace `EDIT_ME_OUTPUT_FOLDER` with a new or empty directory separate from `model_folder`. Keep a redirected console log beside that directory. The receipt remains `Run_Manifest.json` directly inside the standalone output directory.
