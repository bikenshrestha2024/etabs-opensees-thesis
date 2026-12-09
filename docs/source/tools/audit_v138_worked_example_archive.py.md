# V138 startup and wall diagnostic archive audit

Run from the repository root. The first command prints the verified index. The second publishes the index, and the third adds byte-verified copies of all 48 archived artifacts.

```sh
python tools/audit_v138_worked_example_archive.py
python tools/audit_v138_worked_example_archive.py --output-root /path/to/existing-output-owner
python tools/audit_v138_worked_example_archive.py --output-root /path/to/existing-output-owner --copy-artifacts
```

The case lives under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V138_ARCHIVE/<run-id>/`. Its manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. Find the audit at `02_RESULTS/V138_Worked_Example_Archive_Audit.json`. It records relative paths, release and checkout checksums, and the separate startup and wall outcomes. [Output standard](../../OUTPUT_FOLDER_STANDARD.md) · [V138 archive](../../../Worked_Example_V138/) · [Release manifest](../../../MANIFEST_V167.json)

| Folder | Full-copy contents |
|---|---|
| `01_LOGS` | Building startup, building wall failure, single-cell wall diagnostic and processing timing logs |
| `02_RESULTS` | Startup summaries, assumptions, run configuration, histories, drift tables, deformation snapshots and each run's generated isolated model |
| `04_FIGURES` | Archived gravity viewport and both drift profiles |
| `06_REVIEW` | Processing sidecars and timing indexes |

For history inspection select the copied `02_RESULTS` directory. For trial recovery select `02_RESULTS/XY_StartUp` or `02_RESULTS/YX_StartUp`. Each startup retains the original links among its history, relative viewer configuration, isolated model and story masters. [Module 27 recovery guide](../../programs/15_BUILDING_NONLINEAR_TRIAL.md#recover-a-saved-trial)

## Findings

- Both elastic-wall startup trials used illustrative nonlinear RC frame materials. Each saved history contains 11 finite samples, including the initial zero-time state, and reaches 0.05 s of the stated 40.94 s record. Roof peaks and 50 center-drift rows per orientation agree with the histories. Each orientation also contains 100 floor-edge drift rows with critical times inside the saved window. Their `PASS` entries apply to that window.
- Both trials have the same saved isolated-model payload. It contains 77 fully restrained nodes. The archived configuration lists 0.30 live load for both gravity and mass, and the archived global gravity check reconciles about 286,447.789 kN. Current-project support identity, full-gravity equivalence and local joint reactions remain unverified.
- The full-building five-fiber XY trial stopped in gravity preload with OpenSees return code `-3`. The log reports static step index 4 at load factor 0.25. This is separate from the single-cell probes. In those probes, both baseline element configurations report gravity failure. The five-fiber E-SFI cell reached 0.05 s with zero return codes, while the five-fiber SFI cell failed in gravity. Dynamic logs following failed gravity retain that failed-preload status.
- Both startup copies were successfully reopened with the existing recovery reader. The audit ran no structural analysis. Use source-matched motions and verified support, load and material inputs for a current run. Full-record completion and engineering acceptance remain unverified.
