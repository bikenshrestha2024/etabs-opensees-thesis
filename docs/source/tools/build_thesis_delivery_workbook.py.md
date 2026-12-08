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

The scanner skips linked files and directories, and it does not open the contents of the listed workbooks, PDFs, references or archives. The only local file contents used are the saved status JSONs. Unreadable status files remain visible and invalid endpoint values are blank. Store the workbook with the private evidence. For validation, consult the actual saved histories, matching model and motion fingerprints, and applicable engineering criteria. [Stage 38 package verification](../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-a-completed-run-from-saved-results) · [Thesis workflow](../../00_THESIS_DELIVERY_INDEX.md)
