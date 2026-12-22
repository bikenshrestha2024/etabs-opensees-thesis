# `tools/rebuild_saved_project.py`

Rebuilds a saved export in a new folder with a chosen wall mesh size and wall stiffness basis.
The source folder is only read. `Saved_Project_V156` is immutable evidence, so a changed mesh or
stiffness always goes in a separate project.

## Run it

From the repository root (about 20 s for V156):

```sh
python tools/rebuild_saved_project.py Saved_Project_V156 ../Saved_Project_V156_1M_CRACKED
```

| Option | Default | Meaning |
|---|---|---|
| `--wall-mesh` | 1.0 | Largest wall cell edge, m (`wall_max_cell_size_m`) |
| `--wall-basis` | `NBC_TABLE_3_1_CRACKED` | `NBC_TABLE_3_1_CRACKED`, `NBC_TABLE_3_1_UNCRACKED` or `GROSS` |

## What it does

1. Copies the export inputs. The old runtime, analysis results, element map, initial P-Delta files
   and processing records are left behind because they belong to the old mesh.
2. Sets the two config keys and runs `prepare_complete_export`. This also writes a current
   `OpenSees_Runtime_V118`.
3. Writes `REBUILD_RECORD.json` with the source and new model-data SHA-256, factors and mesh counts.

It refuses an existing target folder and nested folders.

## Limits

- **The runtime matters.** The runtime stored in `Saved_Project_V156` does not know the wall
  stiffness key and would build gross walls without a message. Do not copy the config alone.
- It assembles the model and runs no analysis. Run gravity, ESM and MRSM on the new folder.
- Table 3-1 applies to elastic wall shells. The archived V156 FSAM boundary preset in
  `wall_boundary_mapping.py` accepts only the original mesh, so nonlinear wall work on the new
  mesh needs a reviewed pier layout.
- Keep the generated project outside this public repository; it holds the full mesh.

Results: [wall stiffness, mesh and torsion report](../../validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md).
Tests: `tests/test_rebuild_saved_project.py`.
