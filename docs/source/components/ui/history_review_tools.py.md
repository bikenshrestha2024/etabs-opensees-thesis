# history_review_tools.py

**Role:** Local Tk time-history accessibility and review evidence export shared by Linear and Nonlinear time history GUIs. No calls to ETABS, OpenSees, remote APIs, or shell execution.

**Inputs:** Parent Tk frame and its Text widget for scrollbar attachment; an existing output directory path; analysis identifier `linear` or `nonlinear`; optional per-file byte limit.

**Outputs:** Tk scrollbar widgets and a user-confirmed archive under the selected run's `07_EXPORT_ZIP` with a SHA-256 inventory in `REVIEW_EVIDENCE_MANIFEST.json`.

**Publication.** A canonical run and its input, log, or result sections resolve to the same source. The exporter skips earlier reviews, processing sidecars, hidden files, links, existing archives, EDB and credential extensions, and over-limit files. It uses a short staging filename beside the destination. Before publishing, it checks that the ZIP contains exactly one copy of the manifest and of each listed member. It also checks the archived manifest bytes and each member's size, CRC and SHA-256. Publication preserves prior ZIP revisions. The run retains the export timing. Logs may contain local paths. [Shared publication contract](../inputs/output_contract.py.md)

`saved_history_workbook(summary_path)` resolves the workbook with the selected summary's module and revision. It checks `03_EXCEL` in the owning run and the folder beside the summary. When a linear or nonlinear summary has publication metadata, only a successful publication with an exact workbook SHA-256 is eligible. That check also handles a flat export nested under a run with an earlier workbook. The review ZIP remains a snapshot of files in the run, including any prior workbook preserved on a failed retry. The summary in the ZIP records the latest publication status. [Saved results window](history_results.py.md)

**Units:** SHA256 is dimensionless; byte limits in bytes; physical values are copied unchanged. The module does not derive structural results or change kN-m-s quantities.

**Verification:** `python -m unittest discover -s tests -p test_history_review_tools.py -v`; the workflow also checks syntax. Windows Tk manual scrolling and OpenSees executable tests are separate requirements.

**Engineering scope:** This is packaging and UI functionality only, not NBC 105:2025 code acceptance, model calibration or full-record qualification. See `docs/review/20261111_HISTORY_GUI_SECURITY_AND_PHYSICS.md`.


## 2026-12-01 — prefilter history run names before metadata queries

Apply the exact original filename, suffix, token and Review_ZIPs exclusion tests before calling is_file/is_symlink. Preserve Path.rglob traversal, candidate file checks, stable reverse mtime sort, timestamp-tie behavior, missing-run error, and local-only evidence selection. A metadata failure on an unrelated name no longer blocks selection; candidate metadata and traversal errors retain the previous behavior. ZIP creation and manifest hashing are untouched.

Executed local CPython 3.13.5 benchmark using a real temporary synthetic directory tree: 100 runs, 15,000 unrelated CSVs, 200 valid history files, 100 excluded archive-path files, a directory named like a history file, and one file symlink. Seven alternating pairs of two selector scans (linear/nonlinear), median 220.480 → 100.875 ms (2.186×). All 14 pairs of selected relative folders matched. Warm-cache effects were not controlled; no actual project data, Windows disk, peak-memory or whole-workflow timing. The transcribed comparison retained the original sort and used None for a no-match result only; benchmark contained matches. Raw samples: `engineering/agent_edits/2026-12-01/history-run-name-prefilter.json`. Added production regression for timestamp ties, exclusions, both analysis types and unrelated metadata avoidance; CI pending at creation.
