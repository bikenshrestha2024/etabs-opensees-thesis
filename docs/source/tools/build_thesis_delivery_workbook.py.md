# Thesis delivery workbook

Generate a private, filterable Excel workbook from the current repository registers and one local evidence tree. Optionally add the supplied research file tree. The command reads the selected roots and writes a new workbook through the shared report publisher. Choose a fresh output filename each time you refresh the register.

```powershell
python tools/build_thesis_delivery_workbook.py --evidence-root "$evidenceRoot" `
  --attachments-root "$attachmentsRoot" --output "$newWorkbook"
```

| Sheet | Source and meaning |
|---|---|
| Start here | Links to the workflow, source provenance, review register, engineering acceptance, workbook tabs and the local evidence index when present. |
| Input provenance | Dated ETABS source and workbook fingerprint findings copied from the tracked review register. Check **Byte check** and **Windows transfer binding** independently. [Fingerprint register](../../../REVIEW_MAIN/00_INPUT_PROVENANCE/SOURCE_FINGERPRINT_REVIEW.csv) |
| Import retry review | Dated worker completion, retry, and log-retention observations. The sheet records the scope of each check and the separate native acceptance state. [ETABS import review](../../../REVIEW_MAIN/01_ETABS_IMPORT/REVIEW.md) |
| Saved runs | Stage 38 status JSON under the evidence root. XY and YX values are reported endpoints in seconds. A receipt link indicates that the file is present. Use Stage 38's verifier to check the linked publication. |
| Managed runs | Case manifests under the evidence root. Shows the shared manifest check, the recorded solver and engineering states, any issues and the manifest SHA-256. |
| Matched records | Tracked SeismoMatch register. Digitization and record end are in seconds, and matched peak ground acceleration is in units of g. The SHA-256 is the registered source identity. |
| Literature | Master literature index and the existing full-text reading-evidence classifier. Each row retains the original research relevance and any recorded limitations. |
| Files | Local paths for supported documents, models, images, reports, compressed histories and JSON Lines logs. Filter `Run path` to find inventoried artifacts under a managed run. That cell links to the manifest. Python source entries show their paths for opening in an editor. |

The scanner skips linked files and directories. Invalid manifests retain a link and the check issues, with solver status `UNKNOWN` and engineering state `NOT_VERIFIED`. A valid manifest confirms run structure. Use the original source and response artifacts for engineering decisions. Unreadable Stage 38 status files remain visible and invalid endpoint values are blank. Historical outputs without case manifests are still listed in **Files** and, when they have a Stage 38 status, **Saved runs**. Workbook links use the machine's paths. [Output layout](../../OUTPUT_FOLDER_STANDARD.md) · [Thesis workflow](../../00_THESIS_DELIVERY_INDEX.md)

## Recheck one original ETABS export

Select the original export root and its source EDB together. Keep the receipt and assembly report in their original locations under that export. Generate a new private workbook.

```powershell
python tools/build_thesis_delivery_workbook.py --evidence-root "$evidenceRoot" `
  --source-export "$exportRoot" --source-edb "$originalEdb" --output "$newWorkbook"
```

The **Selected source** sheet hashes the EDB, checks the original import receipt against the assembly report and EDB, and separately reads the model-aligned workbook through its existing registration. An incomplete marker takes precedence over an older receipt. An absent receipt, report or registration gets its own status. Failed checks carry diagnostics, and each row retains engineering acceptance `NOT_VERIFIED`. The dated **Input provenance** sheet stays available for reference. [Input-provenance review](../../../REVIEW_MAIN/00_INPUT_PROVENANCE/REVIEW.md)

## Verify local response packages

Add `--verify-response-packages` to check the Stage 38 receipts and response ZIPs found under the selected evidence root. This uses the Stage 38 verifier to compare the solver-status and archive SHA-256 digests and the archived XY/YX identities and endpoints. The workbook reports `TRUNCATED_DIAGNOSTIC` or `FULL_RECORD_NUMERICAL_SCREEN` only after verification. Rows with an absent receipt, missing local ZIP or failed check retain their own status and details.

Successful rows also show the verified lot and ZIP SHA-256, followed by the recorded EDB, assembly report and ETABS import receipt fingerprints when available. The transfer columns reproduce the values from the receipt-bound Stage 38 status. They stay blank for historical statuses without those fingerprints. The workbook checks the saved package and displays the transfer record. Consult the original model transfer and engineering checks for source acceptance.

For a transferred run, preserve the archive filename recorded in the receipt. The scanner checks the sibling `07_EXPORT_ZIP` folder, beside `02_RESULTS`, inside the saved results folder and the recorded path when it is in the selected evidence inventory. If several copies share the filename, the workbook links to the first one that passes the canonical receipt and archive checks. If every candidate fails, the row retains the first failure and has no verified archive link. Verification can take time for large archives and leaves the receipt, ZIP and solver outputs intact. Use the explicit Stage 38 verifier for archives moved elsewhere or renamed. [Stage 38 verification](../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-a-completed-run-from-saved-results)
