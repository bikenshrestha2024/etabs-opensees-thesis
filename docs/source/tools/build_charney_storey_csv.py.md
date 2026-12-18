# Build the Charney storey CSV from an ETABS export

**Source:** `tools/build_charney_storey_csv.py`. Feeds `tools/charney_pdelta_damping_sensitivity.py`.

Reads the ETABS tables **Story Stiffness** (`Stiff X` or `Stiff Y`, kN/m, one output case) and **Story Forces** (axial `P` in kN at `Location` = Bottom, one gravity case, for example the full 1.0D+1.0L case) from an analysis export workbook, opened read-only. ETABS tables carry no elevations, so supply `story,height_m,elevation_m` (story names must match ETABS exactly; `story_name` is accepted as a header).

```powershell
python tools/build_charney_storey_csv.py "D:\...\Analysis_Export.xlsx" --heights heights.csv --stiffness-case EQX --gravity-case "DL+LL" --direction X --out "D:\scratch\storeys_X.csv"
python tools/charney_pdelta_damping_sensitivity.py "D:\scratch\storeys_X.csv" --modes 1 9
```
(`EQX` and `DL+LL` are placeholders: use the case names in your own export.)

## Method and checks
Storey weight = increase of |P| at the bottom of the storey over the storey above (the cumulative sum reproduces the ETABS axial load). The tool stops if a table or unit is not as expected, a story is missing, there are repeated rows (steps), P changes sign, or a weight or stiffness is not positive. It writes only to `--out` plus a `.provenance.json` (source hash, cases, sign convention).

## Limits
Weight is the load carried by the vertical elements in that ETABS case, not the seismic weight of NBC 105:2025 Table 5-1. ETABS story stiffness depends on the case that produced it. The shear-building idealisation, heights from your CSV and the case choice are yours to review. Diagnostic input only; native: not run.
