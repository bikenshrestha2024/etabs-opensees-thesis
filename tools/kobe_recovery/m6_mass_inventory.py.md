# M6 damper mass and gravity inventory

This standard-library check traces 40 viscous damper locations back to the original brace self-weight ledger. The default command prints totals. It leaves all source files, gravity cases and seismic masses unchanged. Run from the repository root and replace the example directory with the archived study.

```powershell
$study = "One_Metre/M6_Edge_Kobe"
python -B -m tools.kobe_recovery.m6_mass_inventory $study
python -B -m tools.kobe_recovery.m6_mass_inventory $study --verify "$study/Load_Path/Damper_Weight.csv"
```

Use `--verify` for a read-only comparison of all columns and rows. Use `--out` with a new private CSV path for an export. The writer rejects existing files and rereads the saved rows. Keep the detail file private because it identifies model nodes, host frames and device assignments.

## Source checks

The reader compares the original XY model digest with `Sizing/Plan.json` and the [diagonal audit](m6_diagonal_paths.py.md) in `Load_Path`. The original XY, original YX and shared-joint XY assignment receipts must agree with the model, workbook fingerprint, link list and selected device values. This checks archived evidence without reopening the source workbook or EDB.

Levels 13 and 25 each contain eight X and twelve Y devices. Each host must connect a column to a wall. The two equal nodal weights must sum to the original diagonal weight and to length times area times source unit weight. The selected section area and chord come from the sizing plan. The [clearance case](m6_extender.py.md) supplies an independent length check.

## Reading the offsets

The [Taylor Devices metric table, page 1](https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions_Metric.pdf#page=1) lists model 20870 at 3,000 kN and ±125 mm. The selected 1,575 mm clevis-to-base configuration uses 975 kg per unit. The approximate hollow structural section (HSS) mass uses the full remaining 5.5271 m, the project area of 20,918.184 mm² converted to m² and an assumed steel density of 7,850 kg/m³. This gives about 907.595 kg per link. Weights use 9.81 m/s² and are positive downward.

| Case across 40 locations | Weight (kN) | Change from source (kN) |
|---|---:|---:|
| Existing diagonal allowance | 457.414 | 0.000 |
| Dampers alone | 382.590 | −74.824 |
| Dampers plus estimated HSS | 738.730 | +281.316 |

Each offset subtracts the existing allowance once. Actual extension lengths, pin inclusion and remaining hardware masses are unverified. These scenarios are sensitivities only. They establish neither the installed weight nor structural adequacy. See the [opening study](m6_opening_study.md) for the related mass discussion.

Run the synthetic tests with `python -B -m unittest discover -s tests -p test_m6_mass_inventory.py`. No solver is required.
