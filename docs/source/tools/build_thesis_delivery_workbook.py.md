# Thesis delivery workbook

Generate a private, filterable Excel workbook from the current repository registers and one local evidence tree. Optionally add the supplied research file tree. The command reads the selected roots and writes a new workbook through the shared report publisher. Choose a fresh output filename each time you refresh the register.

```powershell
python tools/build_thesis_delivery_workbook.py --evidence-root "$evidenceRoot" `
  --attachments-root "$attachmentsRoot" --output "$newWorkbook"
```

| Sheet | Source and meaning |
|---|---|
| Start here | Links to the current workflow, Stage 38, comparison guide and engineering acceptance register. |
| Saved runs | Stage 38 status JSON under the evidence root. XY and YX values are reported endpoints in seconds. A receipt link indicates that the file is present. Use Stage 38's verifier to check the linked publication. |
| Matched records | Tracked SeismoMatch register. Digitization and record end are in seconds, and matched peak ground acceleration is in units of g. The SHA-256 is the registered source identity. |
| Literature | Master literature index and the existing full-text reading-evidence classifier. Each row retains the original research relevance and any recorded limitations. |
| Files | Local paths for supported document, model, image and report types. Links are specific to the machine that produced the workbook. Replayed files appear where they were found. |

The scanner skips linked files and directories. By default it reads the saved status JSONs and lists other local files by path. Unreadable status files remain visible and invalid endpoint values are blank. Store the workbook with the private evidence. For engineering review, consult the actual saved histories, matching model and motion fingerprints, and applicable acceptance criteria. [Stage 38 package verification](../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-a-completed-run-from-saved-results) · [Thesis workflow](../../00_THESIS_DELIVERY_INDEX.md)

## Verify local response packages

Add `--verify-response-packages` to check the Stage 38 receipts and response ZIPs found under the selected evidence root. This uses the Stage 38 verifier to compare the solver-status and archive SHA-256 digests and the archived XY/YX identities and endpoints. The workbook reports `TRUNCATED_DIAGNOSTIC` or `FULL_RECORD_NUMERICAL_SCREEN` only after verification. Rows with an absent receipt, missing local ZIP or failed check retain their own status and details.

Successful rows also show the verified lot and ZIP SHA-256, followed by the recorded EDB, assembly report and ETABS import receipt fingerprints when available. The transfer columns reproduce the values from the receipt-bound Stage 38 status. They stay blank for historical statuses without those fingerprints. The workbook checks the saved package and displays the transfer record. Consult the original model transfer and engineering checks for source acceptance.

For a transferred run, preserve the archive filename recorded in the receipt. The scanner can find it in the sibling `07_EXPORT_ZIP` folder, beside `02_RESULTS` or inside the saved results folder. Recorded paths are used only when already present in the selected evidence inventory. Verification can take time for large archives and leaves the receipt, ZIP and solver outputs intact. Use the explicit Stage 38 verifier for archives moved elsewhere or renamed. [Stage 38 verification](../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-a-completed-run-from-saved-results)
