# Repository archive

Use this index to find preserved launchers and release records. For current execution, use the registered root launchers. Old command names can go through `python tools/run_workflow.py OLD_FILENAME.py`. [Current program index](../docs/programs/00_PROGRAM_INDEX.md) · [Compatibility command](../docs/source/tools/run_workflow.py.md)

| Evidence | Location |
|---|---|
| Four retired workbench startup scripts and their original Git blob IDs | [Startup launcher archive](launchers/README.md) |
| 54 archived launcher snapshots and the 56-row filename map | [Numbering migration baseline](launchers/20261204_numbering_baseline/README.md) |
| 83 superseded release records, including manifests, review tables and logs | [Historical version move register](previous_versions/README.md#move-register) |
| 13 release and research notes grouped by subject | [Historical research notes](previous_versions/HISTORICAL_NOTES/README.md) |
| One committed test-run export (1236 files) and its blob manifest | [Test-run leftovers](test_run_leftovers/README.md) |
| The unreviewed 2026-12-11 review package (26 items, 41 files) and its blob manifest | [Archived review packages](review_packages/README.md) |

## Review and output locations

The archive review matched all 154 historical payloads to their recorded Git blobs. The two filename-map rows whose paths stayed the same point to root entry points. Get their historical contents from the numbering baseline commit. Historical reports may also name original package paths. Use the move register to find their current archive locations. These checks establish file provenance. Native engineering status remains unverified. [Engineering gates](../engineering/rules/ENGINEERING_GATES.md)

Use a separate export or diagnostics owner for new runs and regenerated reports. The shared run creator rejects this repository's archive as an output destination. Existing audit tools can read the archived V144 manifest and V160 release note and publish new results using the standard case folders. [Output folder standard](../docs/OUTPUT_FOLDER_STANDARD.md) · [V144 gravity audit](../docs/source/tools/audit_exploratory_gravity_archive.py.md) · [V160 modal audit](../docs/source/tools/audit_sparse_modal_archive.py.md)

To verify the archived path register and confirm the run creator's output routing, run these checks from the repository root.

```sh
python -m pytest -q tests/test_historical_note_archive.py tests/test_main_launcher_short_alias.py tests/test_workflow_migration_preflight.py tests/test_unified_output_contract.py
```
