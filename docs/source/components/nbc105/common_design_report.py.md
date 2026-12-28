# Report of the common bars

[Source](../../../../components/nbc105/common_design_report.py) · [Test](../../tests/test_common_design_report.py.md) · [Common bars](common_design.py.md) · [Combination check](combination_checks.py.md) · [Elastic member check](../linear_time_history/member_check.py.md)

Writes one Excel file and one Word file about the bars that M0 to M6 share, and about every check with them.

```powershell
python -m components.nbc105.common_design_report "<folder that holds M0 to M6>"
```

`common_design --report` and the button **Same bars M0–M6** do the design, the checks and this report in one go. A layout whose newest bars have no combination check or no elastic member check gets it first, four checks at a time.

The files go to `REPORTS/ALL_LAYOUTS/COMMON_BARS/Bars_<time>`.

| Excel sheet | Content |
|---|---|
| Result | highest use of each member group in each layout, for gravity, ESM, MRSM, SLS and the elastic time histories |
| Design rules | highest use of each member group in the bar design itself, with the raised force beside braces (NBC 105:2025 Annex B §6.2, p. 94) and the shear of yielding ends (Annex A §§4.1–4.3, pp. 60–70) |
| Elastic drift | storey drift, mean of the records |
| Steel weight | tonnes of longitudinal steel, own bars of each layout beside the common bars |
| Beams, Columns, Walls, Coupling beams | bars of every member, listed once, with the layout that governs |
| Method | rules with clause and printed page |

The Word file also states the one bar setup of all shear walls, which `bars_of_walls` reads from the saved design.

The report stops when the bars differ between the layouts or when a check is missing. The weights leave out laps, hoops and horizontal wall bars.

With steel plates in the walls the workbook has a column for the plate, and the Word report names its thickness and its weight. The weight is given apart from the bars. See the guide of the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md).

The table **Codes** and the section *Code by code* list the walls and coupling beams by NBC 105:2025 Annex A, AISC 341, ACI 318-25 and IS 16700. Only NBC 105:2025 and the AISC rule for the plates decide. One value covers M0 to M6, because the common design takes the hardest-worked layout for each member. The values come from [`code_uses`](case_check.py.md).
