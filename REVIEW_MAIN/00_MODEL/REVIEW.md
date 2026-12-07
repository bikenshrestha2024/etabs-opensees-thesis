# Model export and workbook evidence

## Material and section library · 2026-12-07

The workbook already recorded the assembled model hash and the current config hash, but it omitted the config hash recorded when the model was assembled. After a config edit, the workbook could display earlier model rows beside the new config fingerprint without indicating the difference. The provenance sheet now records the assembly config SHA-256 and the result of comparing it with the current config hash. [Workbook source guide](../../docs/source/components/sections/library_excel.py.md)

`MATCH` means the two config digests agree. `MISMATCH` identifies saved model rows from a different config. `NOT_VERIFIED` applies when a valid assembly digest or current config is unavailable, or when the exporter receives tables supplied by a caller. Existing columns and worksheet locations remain compatible. The report retains diagnostic rows for inspection in all three states. A matching pair establishes file correspondence. Native ETABS equivalence, materials calibration, and engineering acceptance require separate evidence. [Findings and tests](../../engineering/agent_edits/2026-12-07/00-model-library-config-provenance.json)

## Earlier model reviews

- [Material and section library export and source basis](20261113_MATERIAL_SECTION_LIBRARY_EXCEL_EXPORT.md)
- [Area integration and independent slab mesh studies](20261113_STAGE02_AREA_INTEGRATION_AND_SLAB_MESH_STUDY.md)
- [Initial P-Delta code hierarchy](20261113_NBC_IS_INITIAL_PDELTA_CODE_HIERARCHY.md)
- [Independent OpenSees component checks and acceptance](20261116_B01_B12_STUDIO_RESULTS_AND_ACCEPTANCE.md)
