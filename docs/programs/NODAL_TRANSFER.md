# 39 — Node-to-node and element-to-element transfer

Checks how force passes through the assembled OpenSees model after the gravity preload. It checks each node's
balance, moves rigid-diaphragm constraint actions to the master node and checks that they close, and lists the force
each element family (wall shell, coupling beam, column, slab, FVD link, ...) delivers at shared nodes and at the
supports. **Diagnostic only, not engineering acceptance.** Method, OpenSees source lines and limits:
[module note](../source/components/validation/nodal_transfer.py.md).

## Main building (from an assembled export)

```powershell
python 39_NODAL_TRANSFER.py --export 'D:\Thesis\Saved export'
python 39_NODAL_TRANSFER.py --export 'D:\Thesis\Saved export' --groups 'D:\Thesis\groups.json'
python 39_NODAL_TRANSFER.py --export 'D:\Thesis\Saved export' --mode nonlinear --research-profile LITERATURE_BUILDING_NL_V161
```

The model is built with the same `build_complete_model` as the gravity analysis, with `preload=True`, so the state is
the builder's full gravity preload (100% DL + 100% LL for the gravity benchmark; seismic weight is a separate case).
The 32 physical supports are the fixed nodes. The 44 shear-wall mesh points remain shell nodes and are checked as free
nodes. Results go to a new `09_SOFTWARE_DIAGNOSTICS/RUNS/PRELOADED/NODAL_TRANSFER/<run>/02_RESULTS/` folder unless
`--out` is given.

`--groups` is an optional JSON file `{"<element tag>": "<family name>"}`, for example to name coupling beams or FVD
links. Without it, families are the OpenSees type plus a geometric class (for example `ShellMITC4:vertical_plate`
for walls and `ShellMITC4:horizontal_plate` for slabs).

## Any other domain (M6 cuts, sub-assemblies)

Save a snapshot from the domain with `save_snapshot` (see the module note), then:

```powershell
python 39_NODAL_TRANSFER.py --snapshot snap_storey13.json --out 'D:\Thesis\Transfer\storey13'
```

## Outputs

| File | Content |
|---|---|
| `Nodal_Transfer.docx` | Word report: summary, support share figure and table, diaphragm closure, family pairs, any flags |
| `Nodal_Transfer.xlsx` | Excel: summary and every table below |
| `Nodal_Transfer.png` | Vertical and X support reaction per element family |
| `Constraint_Transfer.csv` | Per diaphragm master: links, kinds, closure sums, largest free residual |
| `Family_Pairs.csv`, `Family_Interfaces.csv` | Families meeting at shared nodes, and the force each delivers per node |
| `Support_Share.csv` | Each family's share of the support reaction (fixed DOFs only) |
| `Free_DOF_Imbalance.csv`, `Snapshot_Consistency.csv`, `Unresolved_Elements.csv` | Flags, empty when balanced |
| `Nodal_Transfer.json`, `Nodal_Transfer_Snapshot.json` | Full result, and the snapshot for a later re-check |

Status values, first failing check wins: `NONFINITE_VALUES`, `NO_LOAD_STATE`, `INCOMPLETE_ELEMENT_FORCES`,
`SNAPSHOT_INCONSISTENT`, `FREE_DOF_IMBALANCE`, `CONSTRAINT_TRANSFER_OPEN`, `BALANCED_WITHIN_SCREENING_TOLERANCE`.
