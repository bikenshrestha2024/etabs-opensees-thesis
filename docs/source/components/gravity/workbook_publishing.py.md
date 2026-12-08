# workbook_publishing.py — atomic XLSX evidence publisher

**Canonical source:** [components/gravity/workbook_publishing.py](../../../../components/gravity/workbook_publishing.py)

The on-demand gravity, mesh-specific slab load path, ESM and MRSM exports use this shared XLSX publisher. Formula and FEM calculations stay in their original modules.

`publish_workbook(workbook, destination, temp_prefix=".gravity_", temp_suffix=".xlsx")` returns the SHA256 of final workbook bytes. The target must be an XLSX under an unlinked path. The publisher first saves to an exclusive temporary file in the target directory. MRSM uses `.xlsx.tmp` so its review collectors ignore staging files. The publisher opens the workbook with openpyxl in read-only mode and checks the ordered sheet names against the source workbook. It then computes SHA256 in 1 MiB reads and atomically replaces the destination with `os.replace`. Temporary files are deleted on failure.

**Failure behavior:** Interrupted XLSX serialization, corrupt ZIP or locked destination leaves any prior destination intact. Storey-gravity caller records FORMULA_WORKBOOK_EXPORT_FAILED. Mesh-specific caller does not publish a success manifest on failure. ZIP and checksum checks do NOT evaluate formulas, prove source-model equivalence, verify support reactions, or certify convergence.

The publisher binds relative destinations before serialization and checks
the destination and its ancestors for symlinks and detected Windows junctions
before preparing output and again before replacement. The checks cannot
eliminate concurrent directory substitution. [History workbook regressions](../../../../tests/test_history_run_output_contract.py)

The regression suites cover [deferred storey workbooks](../../../../tests/test_deferred_storey_workbook.py), [mesh workbooks](../../../../tests/test_mesh_workbook_publication.py), and [MRSM reports and archives](../../../../tests/test_canonical_review_zip_routes_20261122.py). Native follow-up includes Windows Excel-open file locks, source-matched EDB/config output, full-gravity vs preload source factors, and separate beam, wall and support reactions.
