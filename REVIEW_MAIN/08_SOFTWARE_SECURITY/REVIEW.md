# GUI, output provenance and public-repository security
**RV-SW-001:** P1 OPEN_HIGH — review GUI usability and reliable output export
**RV-SEC-001:** P0 INVESTIGATE — source/private evidence hygiene

## 2026-12-07 — Organized review ZIP publication

The organized exporter used shared ZIP filenames for later revisions. An interruption during compression could leave a new partial snapshot and replace archives still named by an earlier locator. ZIP creation also lacked a readback check against the source digests. All organized modes now use the same dated filename convention in the case's `07_EXPORT_ZIP`. The publisher stages each snapshot and verifies every ZIP's member list, metadata, sizes and SHA-256 before publication. The latest locator advances after the verified bundle publishes. [Organizer guide](../../docs/source/components/ui/organized_results.py.md) · [ZIP routing guide](../../docs/architecture/20261122_CANONICAL_REVIEW_ZIP_ROUTING.md)

Regression fixtures cover interruption after module archives were prepared, a same-size payload change with a valid CRC, a retry that preserves the earlier archives, and the filesystem path budget for staging. Verify the GUI export on the private Windows filesystem and retain the separate history, LFS and dependency review under RV-SEC-001. [Scope and test evidence](../../engineering/agent_edits/2026-12-07/08-organized-review-zip-publication.json)

## 2026-12-07 — Local evidence ZIP publication

The Modal and area-integration exporters share the explicit-file ZIP writer. The prior no-overwrite path built and checked a full ZIP even when the destination already existed. It also used its own reservation and move sequence. Both callers now use the shared staged publication contract. The final `07_EXPORT_ZIP` path receives the archive only after CRC and SHA-256 verification. An existing name raises `FileExistsError` before compression. Modal can then keep its existing revision selection or verified reuse. Source and destination checks use the shared symlink and Windows junction guard. The manifest schema, ZIP placement, and local-only behavior follow the existing contract. [Writer guide](../../docs/source/components/inputs/evidence_archive.py.md) · [ZIP routing guide](../../docs/source/components/inputs/review_zip_paths.py.md)

Regression tests cover an existing archive, failed integrity verification, portable names, and reopening saved Modal and area evidence. The review covers the two writer modules and the publication call sites, with the dated reports in this directory retained as historical records. [Scope and test evidence](../../engineering/agent_edits/2026-12-07/08-evidence-zip-publication.json)

RV-SEC-001 remains open. Check ZIP publication on the private Windows export filesystem and reopen the area workbook in desktop Excel. The archive checks apply to the explicitly selected files. Broader checks of repository history, LFS, dependencies and private source hygiene remain separate. Structural and NBC acceptance remain `NOT_VERIFIED`.

## Earlier review and open items

The November 11 GUI shows crowded button rows, missing gravity 32/76/97 selection plot mode, empty ETABS comparison when native source not available, an apparent `'rz_32_kN'` missing field, duplicate/overlaid MRSM legend entries, missing SLS curves, and blank NLTH T1-X/Y input fields. The interface should display an explicit reason and repair action for each missing dataset, preserve copied run logs and provide scrollbars at every output viewport. Do not turn missing results into drawn zero curves.

**ZIP policy:** one case ZIP or all-module ZIP with nested Gravity, ESM, Modal, MRSM, LTH, NLTH, Comparisons, Logs, Plots and Reports, each with SHA256 manifest, run state, source EDB identity, user redaction summary and omitted-files list. Never silently include raw private EDB, user credential files or sensitive workbooks in a public upload. Avoid recursive packaging of old ZIPs and symlinks; output ZIPs for external sharing should be manually reviewed.

**Security audit limits:** previous tracked-file scan found no candidate secrets among inspected text files but omitted binary/LFS/historical content. Full Git history, LFS and third-party dependencies require independent examination, plus GitHub secret scanning and token rotation if a leak is found. No blanket claim that the public repo is clean.

**Implementation gate:** new GUI and exporter changes require Windows mouse-wheel scroll, keyboard scroll, ZIP integrity, output existence, copy-log and negative path/symlink/oversize tests. This REVIEW_MAIN commit adds **documentation only**, not a functional repair.
