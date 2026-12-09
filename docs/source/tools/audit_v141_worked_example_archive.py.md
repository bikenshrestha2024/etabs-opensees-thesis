# V141 slab load-path archive audit

Run from the repository root. The first command prints the audit. The second publishes the audit in a new case. The third includes copies of the five verified files.

```sh
python tools/audit_v141_worked_example_archive.py
python tools/audit_v141_worked_example_archive.py --output-root /path/to/existing-output-owner
python tools/audit_v141_worked_example_archive.py --output-root /path/to/existing-output-owner --copy-artifacts
```

The case lives under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V141_ARCHIVE/<run-id>/`. The index at `02_RESULTS/V141_Worked_Example_Archive_Audit.json` includes source locations, release and checkout hashes, workbook review findings and the scope of each result. The workbook is resolved through the Excel catalog using its legacy path. [Output standard](../../OUTPUT_FOLDER_STANDARD.md) · [Archived files](../../../Worked_Example_V141/) · [Excel catalog](../../../excel/WORKBOOK_CATALOG.json)

| Folder | Full-copy contents |
|---|---|
| `02_RESULTS` | Slab mesh benchmark and global gravity summary |
| `03_EXCEL` | Catalogued slab load-path formulas workbook |
| `04_FIGURES` | Archived slab and beam mesh figure |
| `06_REVIEW` | Original formula-validation note |

## Findings

- The archived note lists **Storey totals**, **Source detail** and **Read me**, which are absent from the catalogued workbook. All four shared sheets have the formula counts reported in the note. The workbook also contains **Material unit formulas**, with 53 formulas absent from the note.
- The workbook has 28,000 surface rows and 112,000 loaded-node rows. The audit checks each surface formula and its four nodal links. Independent arithmetic reproduces the note's 50,400 kN applied floor-pressure subtotal, which covers Floor Finish, Partition and reduced Live. Slab self-weight is outside that subtotal.
- The archived Live rows use 0.30 for gravity and mass. For present-day project evidence use the current gravity load-path workbook and its full `1.0D + 1.0L` basis. The gravity guide gives the current project procedure. The workbook requests recalculation on open. Excel recalculation and material calibration remain unverified. [Current gravity guide](../../programs/10_GRAVITY.md)
- The archived gravity summary balances about 286,447.789 kN globally. Individual support reactions, the physical support roster and equivalence to the current model remain unverified.
- The isolated OpenSeesPy replay completed all five meshes, from 1 × 1 to 16 × 16, under 144 kN. The largest absolute differences from the saved results were below `4e-12 kN` in reaction, `2e-12 kN·m` in beam bending and `7e-18 m` in downward displacement. This replay covers the isolated slab demonstration. The archive audit itself reads saved files. [Slab benchmark replay](run_v141_slab_benchmark.py.md)
