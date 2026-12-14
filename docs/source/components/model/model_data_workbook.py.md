# Model data workbook

From the project root, run `python -m components.model.model_data_workbook MODEL_DATA.json REVIEW.xlsx`. This creates a separate workbook for the assembled model in kN, m and s. The model index records the source SHA256. Filter the storey, node, restraint, diaphragm, frame, shell, load and provenance sheets by their source identifiers. The audits sheet uses JSON pointers for remaining serialized entries.

Storey elevations and rises are displayed to nine decimal places. The storey sheet retains the serialized height as text for review. OpenSees still uses the original JSON coordinates. **Load totals** shows the saved gravity resultant and the unfactored resultant from the source vectors for each pattern. **Model index** identifies the serialized seismic weight, including restrained nodes, and the serialized restraint policy. Use the run's load-purpose and support ledgers to verify a full 1D+1L gravity benchmark, effective seismic weight, and the physical foundation selection. The workbook is for inspection of inputs.

Use [Export all case JSON to Excel](case_review_workbook.py.md) for a single workbook covering the analysis stages, including model versions, wall roles and saved material assignments.
