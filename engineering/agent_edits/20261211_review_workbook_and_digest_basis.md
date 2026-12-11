# Review workbook and two digest read-basis corrections

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user: show all review and profile results in Excel for item-by-item checking.
- Workbook `Review_profile.xlsx` (sheets: README, Solver_steps, Solver_breakdown with live formulas, Failure_probe, Papers, Open_items, each with Checked and Notes columns) was built locally and handed to the user; workbooks are not tracked outside `excel/`.
- Corrected stale `Read_basis` lines in the L173 and L175 digests (Sections 8.2 to 9 and 4.3 to 5 were read after the earlier wording); regenerated the digest index.
- Observed: a Codex commit (`cc5164b4`) regenerated the master index and removed copy-level upload details from `PDF_inventory`, so the per-paper read-basis notes there now say "Full reading pending." The digests and the workbook hold the current read basis.
