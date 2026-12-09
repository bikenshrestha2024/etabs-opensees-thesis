# V132 worked example archive audit

Run from the repository root. The first command prints the verified archive index. The second saves it in a fresh diagnostics case. Add `--copy-artifacts` to include approximately 245 MB of original checkout files.

```sh
python tools/audit_worked_example_archive.py
python tools/audit_worked_example_archive.py --output-root /path/to/existing-output-owner
python tools/audit_worked_example_archive.py --output-root /path/to/existing-output-owner --copy-artifacts
```

The case lives under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V132_ARCHIVE/`. The report in `02_RESULTS/Worked_Example_Archive_Audit.json` lists release checksums and case-relative destinations. In an index-only run, `layout_path` is the planned destination. A full copy also records `published_path` for each file verified after copying. The case records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. [Output standard](../../OUTPUT_FOLDER_STANDARD.md)

| Folder | Historical evidence |
|---|---|
| `00_INPUT_SOURCE` | Saved generated ESM script |
| `01_LOGS` | MRSM and ESM logs and timing events |
| `02_RESULTS` | Applied gravity load ledger, ULS and SLS modal and MRSM data, and the isolated synthetic setup summary |
| `03_EXCEL` | Three catalogued gravity and ESM workbooks |
| `04_FIGURES` | Saved ESM comparison plots |
| `05_COMPARISONS` | ULS ESM comparison tables and reports |
| `06_REVIEW` | Processing sidecars, modal cache origin records and GUI autofill snapshot |

The audit checks 165 release artifacts, including three Excel workbooks now stored under `excel/historical`. On an LF checkout, 22 match the V167 manifest byte for byte and 143 match after CRLF normalization. Publication copies the original checkout bytes. All three workbooks open in read-only mode and the index records their sheet names and dimensions. [Archive](../../../Worked_Example_V132/) · [Release manifest](../../../MANIFEST_V167.json) · [Workbook catalog](../../../excel/WORKBOOK_CATALOG.json)

## Findings

- Of 75 processing sidecars, 74 report sizes matching either the checkout or the release line endings. The ULS ESM run log sidecar records 3,036 bytes. The release records 3,905 bytes and the LF checkout has 3,876 bytes. The log and sidecar each match their own release checksum. Use the checked log for evidence and retain the sidecar mismatch in any review.
- Each saved limit state includes 40 modes and six MRSM cases covering X and Y with zero, positive and negative accidental eccentricity. The audit checks 25 stories and the saved base shear arithmetic for each case. Both saved modal caches report zero modes at or above 33 Hz. Mode classification and missing-mass review remain open.
- The 26-row gravity ledger reconciles approximately 286,447.789 kN of applied load by level. Base reactions and floor axial force require separate evidence. The saved ULS ESM log reports that this case falls outside the applicability criteria in NBC 105:2025 §3.2.1. Retain the ESM artifacts for reference comparisons.
- The time-history summary contains one synthetic pair in XY and YX. Its generic SeismoMatch metadata differs from the individual motion identifiers, and the two referenced history CSVs are absent from this archive. The index identifies the run as a preliminary synthetic setup check. Use the archive and generated index for historical review. Current-source reproducibility, ETABS equivalence and engineering acceptance remain unverified.
