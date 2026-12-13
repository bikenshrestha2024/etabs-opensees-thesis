# fvd_lot2_setup.py

[REF L116 Tan et al. 2014 Eq. 11, 12, 29; L158 series damper-brace rule]

Builds the inactive FVD lot 2 (20 conventional-outrigger diagonals at storey 3, linear exponent 1) from the exported model data and records a named reviewer's sign-off. Literature procedure result, not a calibration.

| Function | Purpose |
|---|---|
| `candidate_lot2(model, period_s)` | inactive lot, `weight_reviewed` False, one provenance group per device (source L116, K from L158) |
| `sign_off_lot2(lot, reviewer, note, date)` | activated copy; refuses placeholder names, short notes and bad dates; validates every device under strict single-source |

CLI: `fvd_lot2_setup.py candidate --model-data ... --period-s ... --out ...` and `sign-off --lot ... --reviewer "<name>" --review-note "<text>" --reviewed-on YYYY-MM-DD --out ...`. New files only.

Limitations: the sign-off is a person's decision, not a check. Device capacity, stroke and temperature are not checked. The screen uses the exported geometry and one measured period; native confirmation is pending.
