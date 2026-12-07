# Git LFS workbook source recovery

Source: [lfs_workbook_recovery.py](../../../../components/inputs/lfs_workbook_recovery.py)

Handles repository-stored Excel workbook sources that can be represented by Git LFS pointer files. Before using recovered sources in the engineering workflow, verify the actual workbook bytes, source identity and hash. Do not replace an unavailable workbook with another model's spreadsheet or claim that an LFS pointer is a complete Excel archive.

This document describes intended evidence safeguards; review exact implementation, exceptions and caller requirements in the linked source.

## Archive versus Git checkout handling

In a downloaded GitHub ZIP there is no `.git` metadata. The program
cannot automatically execute `git lfs pull` in that archive; it must
request the original verified workbook instead. A real Git checkout can
use automatic LFS recovery when Git LFS is installed and the source hash
matches the registered file. Neither path may silently substitute a
different ETABS project's Excel workbook.

The explicit recovery workflow checks that Git recognizes the candidate worktree and tracks the exact workbook path in its index. A bare `.git` marker is insufficient. This supports regular and linked worktrees. A pointer in an untracked path returns `WORKBOOK_NOT_TRACKED` before running LFS. Recovery still requires the registered SHA-256 before the workbook can be used.

## Conversion audit output

Conversion skips optional pointers before starting LFS or opening a file picker. The worker writes `01_ETABS_EXPORT/00_MANIFEST/Optional_Workbook_Conversion_Audit.json` atomically under the owning export, including when the starting path names a nested analysis stage. If `PROJECT_SOURCES.private.json` exists beside the audit, use its EDB-bound registrations for this preflight. An absent role stays absent, even if older exports have a workbook in that role. Historical root-level audit files remain in place.

The audit records the selected EDB digest, the optional workbook role statuses and available registry identities. Hash verification checks file bytes. Workbook applicability, adopted cells, state and native engineering equivalence require their own evidence. The audit and source registries contain private paths and belong in the local export. [Input provenance review](../../../../REVIEW_MAIN/00_INPUT_PROVENANCE/REVIEW.md)
