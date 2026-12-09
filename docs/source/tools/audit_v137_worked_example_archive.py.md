# V137 literature example archive audit

Run from the repository root. The first command prints the verified index. The second publishes the index, and the third adds byte-verified copies of the 12 archived artifacts.

```sh
python tools/audit_v137_worked_example_archive.py
python tools/audit_v137_worked_example_archive.py --output-root /path/to/existing-output-owner
python tools/audit_v137_worked_example_archive.py --output-root /path/to/existing-output-owner --copy-artifacts
```

Find `02_RESULTS/V137_Worked_Example_Archive_Audit.json` in the new case beneath `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V137_ARCHIVE/`. The case manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. The index contains relative source and destination paths, checkout and release checksums, and the separate scopes of the portal, time-step sensitivity and wall checks. [Output standard](../../OUTPUT_FOLDER_STANDARD.md) · [V137 archive](../../../Worked_Example_V137/) · [Release manifest](../../../MANIFEST_V167.json)

| Folder | Evidence in a full copy |
|---|---|
| `00_INPUT_SOURCE` | Portal profile and wall material card and helper script |
| `01_LOGS` | Original portal run log |
| `02_RESULTS` | Portal histories and summaries, wall capability result and audit index |
| `04_FIGURES` | Archived portal comparison figure |
| `05_COMPARISONS` | Archived comparison and time-step sensitivity summaries |

To open the copied portal histories in Module 15, select `02_RESULTS/RC_Portal_Direct_Integration` as the demo output folder, then choose **View saved graphs / animation**. [Module 15 guide](../../programs/09_LITERATURE_COMPONENT_DEMO.md)

## Findings

- Both archived portal histories contain 12,465 finite samples, including the initial state and the 31.16 s endpoint. Roof drift, absolute acceleration, and the recorded displacement and strain peaks reconcile with the CSVs. Saved peak roof displacements are approximately 50.47 mm for the elastic initial-tangent case and 62.98 mm for the nonlinear fiber case.
- Both ground-acceleration channels match the bundled El Centro samples interpolated with the archived factor of 9.80665 m/s² per g. The bundled AT2 file matches the release with its original terminal CRLF reconstructed. The archived summaries omit a source digest, so the exact original file identity remains unverified. [Bundled motion](../../../benchmarks/elCentro.at2) · [Current gravity constant](../../../components/nbc105/constants.py)
- The archived sensitivity summary reports a step reduction from 0.0025 s to 0.00125 s and relative changes of about 0.00456% for elastic and 0.02828% for nonlinear. The refined histories are absent, so those changes remain summary evidence.
- The single-cell wall result contains six nodal displacement and 24 element force components. The fiber tags and five stress conversions agree with the archived material card. This is a small-load element capability check. Experimental wall validation and project material calibration remain unverified.
- A separate Linux run with the current OpenSeesPy 3.8.0 engine completed both 31.16 s portal histories and the wall capability probe. Its portal used the current 9.81 m/s² per g. Project engineering acceptance remains unverified.
