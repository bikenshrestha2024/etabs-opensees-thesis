# Taylor damper scenarios in OpenSees

[Case code](../../../../components/nonlinear_time_history/taylor_case.py) · [Workbook and references](../../../../excel/verification/damper_design/README.md) · [Reader](../sections/taylor_workbook.py.md) · [Geometry](../sections/fvd_placement.py.md)

1. Use **Load path and devices → Taylor Excel** or **NLTHA → Taylor Excel**. Save a new copy and edit the project columns in Excel. Keep all original formulas. Equivalent formulas rewritten by a different editor can fail the template signature. Save and close the workbook. Inspect groups C and D at Storey 13 and E and F at cap 25. The example column never supplies values.
2. Select the original clean, completed OpenSees export. Use **Import FVD placement** to load the ten crossed bays from the Storey 13 placement workbook. The new sizing copy records 20 Storey 13 and 20 matching cap diagonals, their export and solver IDs, and their workbook and model fingerprints. You can also enter the 20 Storey 13 export IDs in Locations G5:G24 manually and leave unknown cap and solver IDs blank. The application derives those from geometry, checks supplied IDs and rejects a pin length exceeding the node chord. Each staged link replaces the selected brace. Its K includes the series compliance of a single extender and unit, summed across identical independent parallel assemblies. A separate shared extender needs different modelling.
3. Choose a lower, nominal or upper Cd case and a fresh directory outside the source folder. Open Taylor_FVD_Layout.json and inspect all 40 positions. The copy starts inactive. Preserve the workbook, generated overrides and six conversion files. A blank review cannot authorize a run.
4. Have the engineer independently verify the five checks in Taylor_FVD_Review.json against drawings, tested parameters, clearances, weights, connections, thermal travel and load path. Record reviewer and evidence references. A completed review is a declaration, with no cryptographic authentication. From the same clean source, workbook and bound, choose **Stage with completed review** and a second new destination. This enables the scenario. Keep all scenario folders private. Recreate them after any source change.
5. Use the staged model with its own readiness record or the direct research runner. Review the generated preflight and each orientation separately. Missing coupled force (Trial only) is restricted to research. A numeric entry alone cannot establish qualification.

## Command line

The current template uses the ETABS grid for both levels. **Import FVD placement** recognizes the complete legacy bay schedule and translates its labels to the matching geometry while preserving the source cell and member IDs.

Run from the repository root. Omit all flags for offline inspection. The second staging command requires an independently completed review.

```sh
python -m components.nonlinear_time_history.taylor_case Project.xlsx --model-folder CleanExport --stage Candidate --bound upper
python -m components.nonlinear_time_history.taylor_case Project.xlsx --model-folder CleanExport --stage Reviewed --bound upper --review Candidate/Taylor_FVD_Review.json
```

Use the [direct runner](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md) with `--model-folder Reviewed --expect-outrigger-storey 13 --check-only` plus the event and analysis arguments. The staged workbook is detected automatically. An explicit `--taylor-workbook Project.xlsx` must have the same bytes. Never combine this with the independent 20-link option.

## Demand feedback

For each accepted step after gravity, reconstruct piston travel as the incremental link extension minus the change in signed basic force divided by group K. Infer peak speed from (peak absolute force / group Cd) raised to 1/α. For an equal parallel group divide force by the number of units. Each unit takes full travel. These are gap-free Maxwell assumptions. Verify sign, offsets, initial stroke, temperature, velocity range and actual connections independently.

Taylor_FVD_Demands.csv reports link peaks and per-column maxima for Sizing rows 8, 9 and 16. Review the envelope across records, orientations and coefficient bounds before updating a new workbook copy. Row 9 is incremental piston change in mm before the separate allowance. Row 16 is the total force in kN at one diagonal. Never sum the forces from separate locations. REVIEW and EXCEEDS are screening results. A truncated history only covers the accepted interval.

Taylor Devices Inc., *Fluid Viscous Dampers, General Guidelines for Engineers Including a Brief History*, 3-24 digital edition, printed pp. 43–44, Eqs. 7.1.4–7.1.6 and Table 7.1.1. No DOI stated. See the workbook Sources tab and T3 digest. The incremental reconstruction and review workflow are project calculations.

## Assignment identity for preset layouts

A layout review records resolved storeys, bays, solver tags and endpoints. The same input spreadsheet and structural assembly can support different placement maps. A previous review for X devices on the belt cannot activate the revised M6 outrigger and cap mapping. The original workbook cells retain their sizing role. Single-level M2 and M4 remain research trials.
