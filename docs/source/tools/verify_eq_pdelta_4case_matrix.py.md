# Offline four-case EQ P-Delta matrix

`execute_matrix(config_path, out_dir)` reads the saved-response index
and runs the existing case contract and response comparison.
Case evidence with missing source files produces explicit blocked rows.
See the [example](../../../examples/README.md) for a runnable index.

Use a new or empty output directory. The command reserves it before creating
case reports. A failed run can leave diagnostic case files, and its reservation
prevents future attempts from mixing those files with another matrix.

The workbook and strict JSON are staged before publication. The JSON is
published last and represents the completed reporting step, including any
blocked rows. When openpyxl is unavailable, the JSON is the only matrix file.
The tool runs offline on existing data. Native acceptance requires independent
evidence for the case definitions, sources, and responses.
