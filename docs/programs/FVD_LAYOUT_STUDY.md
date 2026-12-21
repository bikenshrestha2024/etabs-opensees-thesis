# 43 — FVD layout study

Compares damper layouts for the damped outrigger:

* **where:** the outrigger storey;
* **which braces:** core-outrigger diagonals CO, plus the belt truss BT and/or the cap truss CT;
* **which direction:** X, Y or both.

Every layout uses one common device set, the sized Storey 13 lot. A fast elastic screen ranks the layouts by added
damping ratio. The launcher then writes inactive override files for the best ones, ready for NLTHA.

**Research screen, not engineering acceptance.** Method and limits:
[layouts and sizing](../source/components/sections/fvd_layout_study.py.md),
[screen](../source/components/sections/fvd_layout_screen.py.md).

## 1. Make one export per outrigger storey (height scan)

Use the existing outrigger layout builder with `--damped` and `--belt --cap`, so that the BT and CT braces exist,
for each storey to test (3, 5, …, 23). Each export holds the outrigger at one storey. See
[outrigger_layout](../source/components/model/outrigger_layout.py.md).

## 2. Screen and rank

```powershell
python 43_FVD_LAYOUT_STUDY.py --device-set 'D:\Thesis\Storey13 FVD case' `
  --exports 'D:\Thesis\layout_S05' 'D:\Thesis\layout_S13' 'D:\Thesis\layout_S19' `
  --roof-amplitude 0.25 0.30 --out 'D:\Thesis\fvd_layout_study'
```

* `--device-set`: the staged Storey 13 case folder. Its override file gives K, Cd and alpha for X and Y.
* `--roof-amplitude X Y` (m): the roof displacement used for every layout. Take it from your elastic design run
  (launcher 23 or 24) or from the Storey 13 screen. The numbers above are placeholders, not building values.
* `--roles`, `--directions`, `--bases`: narrow the set. By default all role sets, all directions and both bases
  (`SAME_DEVICE`, `EQUAL_TOTAL`) are run.
* `--write 3` (default): override files for the top 3 layouts per direction and basis. Use `--write all`, or list
  names such as `--write S13_CO_BT_XY_EQUAL_TOTAL,S19_CO_XY`.
* `--no-screen`: no OpenSees run. It writes every override file, for example to review the device counts first.

The first layout with a new alpha builds the Maxwell table (about two minutes). Each layout then needs one eigen
analysis.

## 3. NLTHA of the chosen layouts

For each override file:

1. Review it. A named reviewer signs the device values, capacity, stroke and connections (`weight_reviewed`).
2. In a **copy** of that layout's export, run `fvd_study.py check-lot` with `FVD_LAYOUT_STUDY.json` and the run id,
   then put the signed file in place of `OpenSees_Element_Overrides_V125.json`.
3. Run the existing NLTHA (launcher 31 or the run matrix) with the same registered ground-motion pair for every
   layout.
4. Record each run in the `fvd_study` ledger. Compare with launcher 42 (stiffness change) and the lot comparison.

## Outputs

| File | Content |
|---|---|
| `FVD_Layout_Study.docx` | Word report: device set, ranking figure, top five per direction and basis |
| `FVD_Layout_Study.xlsx` | Excel: device set, ranking, device demand, layouts |
| `FVD_Layout_Ranking.png` | Added damping of the top 15 layouts per direction and basis |
| `Layout_Ranking.csv`, `Device_Demand.csv`, `Layouts.csv` | Ranking, per-device demand, every layout (and skipped ones) |
| `overrides/*.json`, `FVD_LAYOUT_STUDY.json` | Inactive override files and the study file for the ledger |
| `FVD_Layout_Study.json` | Full result |
