# V134 worked example archive audit

Run from the repository root. The first command prints the audit index. The second creates a standard source-only case. The third includes byte-verified copies of the 35 release artifacts.

```sh
python tools/audit_v134_worked_example_archive.py
python tools/audit_v134_worked_example_archive.py --output-root /path/to/existing-output-owner
python tools/audit_v134_worked_example_archive.py --output-root /path/to/existing-output-owner --copy-artifacts
```

The index is `02_RESULTS/V134_Worked_Example_Archive_Audit.json` under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V134_ARCHIVE/<run-id>/`. It records the relative source and destination paths, checkout and release checksums, and review findings. Publication records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. The V134 files and both centralized workbooks remain in their archival locations. [Output standard](../../OUTPUT_FOLDER_STANDARD.md) · [V134 archive](../../../Worked_Example_V134/) · [Release manifest](../../../MANIFEST_V167.json)

| Folder | Full-copy contents |
|---|---|
| `01_LOGS` | Gravity, MRSM and irregularity logs |
| `02_RESULTS` | Gravity, ULS and SLS MRSM groups with their deformation JSONs, irregularity tables, and `Preliminary_Linear_Summary` with the Loma Prieta summary and input audit |
| `03_EXCEL` | ULS and SLS MRSM workbooks |
| `04_FIGURES` | Saved MRSM, irregularity and preliminary linear figures |
| `05_COMPARISONS` | V132–V134 MRSM base shear comparison |
| `06_REVIEW` | Saved GUI and workbook checks |

## Findings and follow-up evidence

- The gravity JSON records 77 unique reaction rows with three force components. They sum to 286,447.789 kN vertically and reconcile with the saved global balance. Reaction moments and physical support identity are unverified. Use source-matched supports and complete six-component native joint data to assess the current 32-support case.
- The six ULS and six SLS MRSM base shears match the V132 values in the saved comparison. Its maximum absolute difference is 0 kN. Both Excel case summaries match the corresponding V134 state and case identities and scaled shears. The nodal results are archived CQC component envelopes. Keep them separate from simultaneous displacement states or member combination checks. [V132 audit](audit_worked_example_archive.py.md) · [Workbook catalog](../../../excel/WORKBOOK_CATALOG.json)
- Both irregularity CSVs match the JSON. The review has 456 `PASS`, 50 `IRREGULAR` and three `NOT EVALUATED` rows. The 50 irregular findings are X and Y re-entrant projections across 25 storeys. Resolve both weak-storey directions and in-plane discontinuity with reviewed strength and load-path evidence.
- The saved linear summary describes one Loma Prieta pair in XY and YX over about 39.98 s. The input audit records 7,996 and 7,997 samples and the historical acceleration factor of 9.80665 m/s² per g. The current project constant is 9.81 m/s². Both history CSVs are absent from the archive, so accepted samples and handling of the shorter component remain unverified. Keep this evidence in the preliminary summary scope. [Current gravity constant](../../../components/nbc105/constants.py)
