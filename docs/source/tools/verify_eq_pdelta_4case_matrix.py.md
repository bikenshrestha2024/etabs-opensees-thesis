# Offline four-case EQ P-Delta matrix

`execute_matrix(config_path, out_dir=None, *, output_root=None)` reads the saved-response index
and runs the existing case contract and response comparison.
Case evidence with missing source files produces explicit blocked rows.
See the [example](../../../examples/README.md) for a runnable index.

Use `--output-root` with an existing local export. The managed run saves the
exact input index in `00_INPUT_SOURCE`, the matrix JSON in `02_RESULTS`, the
matrix workbook in `03_EXCEL`, and the per-case reports in `05_COMPARISONS`.
Its `CASE_MANIFEST.json` records a completed report as
`PREFLIGHT_ONLY_NO_SOLVER_RUN` and keeps structural acceptance `NOT_VERIFIED`.
Use `--out` for the standalone layout in a new or empty directory. Both modes
reserve one directory per attempt and preserve partial files if reporting fails.

The workbook and strict JSON are staged before publication. The JSON is
published last and represents the completed reporting step, including any
blocked rows. When openpyxl is unavailable, the JSON is the only matrix file.
The tool runs offline on existing data. Native acceptance requires independent
evidence for the case definitions, sources, and responses.
