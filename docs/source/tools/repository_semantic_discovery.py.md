# Pinned repository source discovery

The [discovery tool](../../../tools/repository_semantic_discovery.py) inventories committed Git paths and Python symbols at `HEAD`. Work from a checkout with no visible tracked changes. The tool parses committed blob bytes and excludes untracked files. It reports classes, functions, imports, potential file I/O and exact duplicate Git blobs. A path's `exists` column describes the local checkout. Use the Git blob and Python file hashes for source identity.

```powershell
python tools/repository_semantic_discovery.py --root . --project "D:/Thesis/PrivateExport"
python tools/repository_semantic_discovery.py --root . --out "D:/Thesis/Audits/source-discovery-01"
```

`--root` selects the Git checkout to inventory. `--project` accepts an existing export or a folder within one of its analysis stages and creates a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/REPOSITORY_SEMANTIC_DISCOVERY/<run-id>/`. The manifest is in `00_INPUT_SOURCE` and the bundle is in `02_RESULTS`. With `--out`, the same files are written directly into the selected directory. The legacy default is `AUDIT_RUNS/semantic_discovery` relative to the working directory. The final CLI JSON includes the pinned `head` and the `output` directory.

| File | Use |
| --- | --- |
| `DISCOVERY_SUMMARY.json` | Pinned Git SHA, counts, AST issues, acceptance states and SHA-256 for each companion report |
| `READ_ME_FIRST.md` | Navigation and scope summary |
| `TRACKED_INVENTORY.csv` | Paths, categories and Git blob identity |
| `SYMBOL_DISCOVERY_NOT_REVIEWED.csv` | Class and function locations and Python file hashes |
| `IMPORT_EDGES.csv` and `RESOLVED_IMPORT_CLASSIFICATION.csv` | Direct import statements and static candidate targets |
| `OUTPUT_READER_WRITER_REVIEW_QUEUE.csv` and `SUSPICIOUS_PATTERN_QUEUE.csv` | Candidate sites for focused manual review |

Publication refuses linked paths or existing report files. The JSON summary is published last. If an I/O failure leaves companion files without the summary, preserve the failed bundle and rerun to a fresh destination. A completed inventory with AST issues writes the report and exits `2`. The successful static run records solver status `INCOMPLETE` and engineering acceptance `NOT_VERIFIED` in the manifest. Symbol discovery and candidate imports do not establish semantic review or runtime dependencies. Native Windows and ETABS/OpenSees acceptance require separate evidence. [Folder review and findings](../../../engineering/agent_edits/2026-12-07/05-source-discovery-output.json)

## Verify a saved or copied bundle

```powershell
python tools/repository_semantic_discovery.py --verify-bundle "D:/Thesis/Audits/source-discovery-01"
```

Use the directory that contains `DISCOVERY_SUMMARY.json`. For managed runs, select `02_RESULTS`. Verification compares the seven report files with the checksums recorded in the summary. It reads the bundle without opening a Git checkout and returns the recorded revision and verified file count. Older summaries remain readable and need a fresh discovery export for checksum verification. Use an independently retained summary or digest when you need to establish the origin of a copied bundle.
