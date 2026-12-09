# tools/audit_output_layout.py — source guide

**What:** read-only audit of one run directory against the [uniform output-folder standard](../../OUTPUT_FOLDER_STANDARD.md). `audit_run_layout(run_dir)` returns `{run_dir, ok, missing, unexpected, symlinks, manifest_issues, status}`.

**When:** after a run, or before archiving or citing one, to confirm it follows `create_case_run`'s layout.

**Why:** producers differ (see the standard's producer table); a quick check shows which run folders are non-conforming without touching them.

The tool passes problems from `inspect_case_manifest` through as `manifest_issues`. It lists the immediate run entries with `os.scandir` and reports symlinks separately. A pass requires the directories declared for the run's layout, with no unexpected entries, linked entries or manifest issues. A compact Modal run has seven run-local directories because `07_EXPORT_ZIP` belongs to the Modal stage. Status is always `LAYOUT_ONLY_NOT_ENGINEERING_ACCEPTANCE`.

**Where:** source `tools/audit_output_layout.py`; tests `tests/test_audit_output_layout.py`. CLI: `python tools/audit_output_layout.py RUN_DIR [--json]`, exit 0 if ok else 1.

**Which:** directory names and `00_INPUT_SOURCE/CASE_MANIFEST.json` only. It opens no model, imports no solver and does not touch any EDB.

**Who:** software maintainer owns the tool; the thesis author owns any engineering reading of a run.
