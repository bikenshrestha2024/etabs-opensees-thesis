# Review load purposes in a saved ETABS export

In the main ETABS/OpenSees workbench, select the export and use **Export load purposes to Excel and JSON**. Choose a review location. Enter the roof storey only when the model author confirms using the generic Live pattern for that roof. The command-line equivalent is:

```powershell
python -m components.model.load_audit_review CASE_FOLDER REVIEW_FOLDER --shared-roof-story "Storey 25"
```

The workbook and two JSON copies use the selected configuration for extracted ETABS rows. They retain saved factors for assembled rows when those factors are present. The raw source, assembled audit, selected config and model hashes identify the reviewed inputs. The report computes its model ledger from unfactored model loads only when the selected model binds to the selected config.

Each reviewed row starts with the unfactored vertical load. It reports full gravity with 1.0 on recognized permanent and imposed loads, the configured seismic gravity preload, and the seismic weight contribution before converting to mass. Positive seismic weight corresponds to negative vertical gravity force. The area sheets show the native ETABS assignment value and load-set scale alongside the assembled global Z pressure and panel area. The comparison checks the number and sum of source and assembled entries by native object and load pattern. Where both reports contain multiple assignments, the summed check is explicitly marked for review.

NBC 105:2025 §§8.1.1.2 and 9.3.1.2 direct time-history gravity to §5.2. Table 5-1 gives 0.60 for storage, 0.30 for other imposed loads, and 0.00 for roof live. When the user identifies a roof modelled with generic Live, the report records the declared assignment separately from the NBC occupancy classification. It shows the roof-live sensitivity alongside the saved model values. [NBC 105:2025](https://studylib.net/doc/28488099/nbc-105-2025-seismic-design-of-buildings-in-nepal-lqqvx6a)

The signed P–Delta worksheet reports saved elastic checks, saved and expected fingerprints, and the outstanding nonlinear transfer status. The reports are evidence for review. Solver input and readiness approval are separate.

## Linked slab-transfer review

`review_slab_transfer(data)` reads the selected assembly in memory. It compares the downward component of each source contribution in `load_provenance` with the negative global-Z entry in the unfactored nodal pattern, keyed by pattern and node. This catches changes that cancel in a building-wide sum. The report shows the maximum difference in kN and a mismatch count. Legacy assemblies without provenance retain geometry and show the unavailable force check.

The floor review counts shared beam, column and wall node IDs, checks slab regions for a connection to a frame or wall, and counts slab nodes participating in rigid diaphragm constraints. Connection counts can overlap. Explicit slab loads and slab self-weight come from their own assembly contributions. No gravity or seismic-mass factor is applied to either column. The connected topology supports slab vertical transfer while a rigid XY diaphragm controls Ux, Uy and Rz. A connected mesh and reconciled ledger do not measure member force sharing. That requires solved interface forces and a matching ETABS reference. [OpenSees rigid diaphragm](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html)
