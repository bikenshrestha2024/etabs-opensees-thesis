# Review load purposes in a saved ETABS export

In the main ETABS/OpenSees workbench, select the export and use **Export load purposes to Excel and JSON**. Choose a review location. Enter the roof storey only when the model author confirms using the generic Live pattern for that roof. The command-line equivalent is:

```powershell
python -m components.model.load_audit_review CASE_FOLDER REVIEW_FOLDER --shared-roof-story "Storey 25"
```

The workbook and two JSON copies use the selected configuration for extracted ETABS rows. They retain saved factors for assembled rows when those factors are present. The raw source, assembled audit, selected config and model hashes identify the reviewed inputs. The report computes its model ledger from unfactored model loads only when the selected model binds to the selected config.

Each reviewed row starts with the unfactored vertical load. It reports full gravity with 1.0 on recognized permanent and imposed loads, the configured seismic gravity preload, and the seismic weight contribution before converting to mass. Positive seismic weight corresponds to negative vertical gravity force. The area sheets show the native ETABS assignment value and load-set scale alongside the assembled global Z pressure and panel area. The comparison checks the number and sum of source and assembled entries by native object and load pattern. Where both reports contain multiple assignments, the summed check is explicitly marked for review.

NBC 105:2025 §§8.1.1.2 and 9.3.1.2 direct time-history gravity to §5.2. Table 5-1 gives 0.60 for storage, 0.30 for other imposed loads, and 0.00 for roof live. When the user identifies a roof modelled with generic Live, the report records the declared assignment separately from the NBC occupancy classification. It shows the roof-live sensitivity alongside the saved model values. [NBC 105:2025](https://studylib.net/doc/28488099/nbc-105-2025-seismic-design-of-buildings-in-nepal-lqqvx6a)

The signed P–Delta worksheet reports saved elastic checks, saved and expected fingerprints, and the outstanding nonlinear transfer status. The reports are evidence for review. Solver input and readiness approval are separate.
