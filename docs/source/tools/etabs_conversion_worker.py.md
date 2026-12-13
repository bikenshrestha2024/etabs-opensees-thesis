# tools/etabs_conversion_worker.py

**Responsibility:** spawn-safe, independent ETABS source-to-OpenSees conversion process invoked by `components.ui.application.App._run`; original `convert_model` is reused without changing numerical/geometry assignments.

The worker uses ETABS only as the reader for the reference model and assignments. The connected assembly and later analysis run in OpenSeesPy. Saved FNA output serves as optional historical comparison evidence. [Windows handoff and OpenSeesPy run](../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#transfer-the-reference-model-once)

The worker receives `--edb`, `--output`, optional `--include-live` and `--categorize`. It creates the project output layout, checks optional gravity workbooks without blocking EDB extraction, runs existing `convert_model` on the same worker main thread that owns ETABS COM, verifies that the expected `OpenSees_Complete_Export_Report_V118.json` exists, and optionally produces organized export mirrors.

Optional workbook availability is recorded in `01_ETABS_EXPORT/00_MANIFEST/Optional_Workbook_Conversion_Audit.json`. The worker skips optional LFS pointers, leaving workbook recovery to the explicit evidence workflow. [Workbook recovery and audit guide](../components/inputs/lfs_workbook_recovery.py.md)

The worker emits timestamped stages to stdout and prints a final `[WORKER_RESULT]` when the export has completed its software checks. The workbench captures stdout and stderr in a new `09_SOFTWARE_DIAGNOSTICS/ETABS_Conversion_Worker_<attempt>.log` for each launch. Failure leaves the traceback in that attempt's log. Existing logs remain available for review.

The worker takes an exclusive local lock at `01_ETABS_EXPORT/00_MANIFEST/.etabs-import.lock` before creating the export layout. An overlapping import into the same export exits before modifying model files. The operating system releases the lock when the worker exits or is terminated. The lock file stays in place for subsequent attempts.

Before updating export files, the worker writes `01_ETABS_EXPORT/00_MANIFEST/IMPORT_INCOMPLETE.json` in the selected case. It requires an unlinked fresh assembly report, an empty `assembly_errors` list and `elastic_assembled=true`. It then publishes `IMPORT_COMPLETION.json` atomically in the same manifest directory. The completion record binds the EDB SHA-256 to the exact validated bytes of the root-level `OpenSees_Complete_Export_Report_V118.json` and records the two readiness flags separately. The worker reports the completion path and clears the incomplete marker, including any older `00_SOURCE_MANIFEST/IMPORT_INCOMPLETE.json`, only after publication.

Failure or cancellation before completion leaves the incomplete marker in place. Use that marker to identify the current attempt, even if the folder still contains a completion record from an earlier successful import. Workbench review and numbered input actions recognize both marker locations through nested analysis-stage selections. Independently selected rebuilds retain their own scope. Older completed exports without these records remain readable.

Before ETABS opens its private working copy, the converter checks the copy's SHA256 against the EDB digest already recorded in the project context. This catches an EDB replacement between source registration and COM startup, even when the replacement has the same file size.

**Constraints:** do not add any Tk calls or model-state mutation beyond the existing conversion pipeline. Never open source EDB in write mode or change its hash. COM process must not be moved to an ordinary Python thread. No source/derived model files may be committed publicly. Cancel terminates the worker process; separately spawned ETABS processes may remain and must be inspected by the operator.

**Testing:** `tests/test_etabs_conversion_gui_isolation.py` and `.github/workflows/etabs-conversion-gui-isolation.yml` are non-native source-level tests. A Windows run with native ETABS installed is required to validate the COM/ETABS worker lifecycle and no-save source policy. [Freeze investigation](../../../REVIEW_MAIN/08_SOFTWARE_SECURITY/20261116_GUI_FREEZE_CHILD_PROCESS_ETABS_EXPORT.md)

The worker accepts `--expect-outrigger-storey 13 --expect-cap-storey 25` for the Storey 13 study variant with a cap. Leave the cap flag off for a conventional outrigger plus belt truss model without a cap. The worker derives cap presence from the selected export. It validates actual brace elevations and the assembly geometry digest before publishing completion. Omit these flags for an undeclared layout. The verified geometry identity from a new assembly is still recorded in the receipt. See the [model identity guide](../components/model/input_identity.py.md).
