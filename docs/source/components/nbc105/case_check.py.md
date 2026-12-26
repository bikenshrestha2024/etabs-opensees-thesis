# NBC 105 result check

[Source](../../../../components/nbc105/case_check.py) · [Run all checks](../model/run_all_checks.py.md) · [Reinforcement design](reinforcement_design.py.md)

Reads the newest finished runs of one export and writes a table of value, limit, clause, result and source. The source is the printed page of NBC 105:2025 or the DOI, from [report_sources](../validation/report_sources.py.md).

```powershell
python -m components.nbc105.case_check "<export>"
```

| Checked | Clause of NBC 105:2025 |
|---|---|
| Storey drift of static, spectrum and nonlinear runs | 5.5.3 |
| Static method allowed for ULS | 3.2.1 |
| Modal mass, spectrum base shear | 7.3, 7.5 |
| Bars of beams, columns, joints, walls and coupling beams | Annex A 4 and 5 |
| Length over thickness of the connected wall with its openings, a single pier is `REVIEW` | Annex A 5.1(3), 5.6(1) |
| Wall shear of nonlinear runs | ACI 318-25 §A.11.3.2.1, p. 630. Annex A 5.2 is a side value there |
| Steel plates in the walls | ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Coupling-beam rotation of nonlinear runs | [Naish et al. (2013)](https://doi.org/10.14359/51686161), Table 5 |
| Number of earthquake pairs with a full nonlinear run, one direction is enough | 9.3.2.1 |
| Pairs run in both directions | 9.3.2.3(c) |

Give several exports and `--compare Layouts.csv` to set them side by side.

`REVIEW` marks a partial record, a value that an older run did not record, or a point that needs judgement. `NOT RUN` marks a missing result. The table is a screen. The engineer decides on acceptance.

NBC 105:2025 §9.3.2.3(c) asks for two analyses of each pair, with the two components interchanged. A full nonlinear run takes many hours, so this project accepts one direction as a check. The pair is then counted, and the row for both directions shows `REVIEW`. It becomes `PASS` when XY and YX are both finished. One direction is a project choice and does not meet the clause.

The wall shear row separates piers above the stress limit from piers that need more horizontal steel. A second row grades whole walls on the planes through their openings (Annex A §5.6(1), printed p. 79) when the run saved that check. Two more rows give the highest wall shear against [ACI 318-25](../nonlinear_time_history/aci_wall_shear.py.md). A value above 1.00 in one record is shown as REVIEW, because the mean of the records decides.

The command reports the checks available for a single export. For a cross-layout comparison with per-case file checks use [Linear comparison](../model/linear_layout_matrix.py.md).


NBC 105:2025 Annex A decides `PASS` or `FAIL` for walls (§§5.1–5.7) and coupling beams (§5.5). The IS 16700 §8.5.8 shear limit is a side reference. It is always `REVIEW`, never `FAIL`, because NBC 105 does not contain that limit. A design saved before 24 December 2026 keeps the IS flag in its reason. The table ignores it there too.

## Coupling beam comparison

The Annex A §5.2 wall ceiling on a beam is a project sensitivity reported as REVIEW. Anchorage and axial interaction require separate checks. A missing bar selection still fails the §5.5 section check. §5.5 sets no maximum shear stress for a coupling beam. The count above the IS §8.5.8 limit stays visible as a side reference.

## Load combinations

One row for each limit state shows how many saved combinations every member passes (§3.6.1, printed pp. 19–20). The command repeats the [load combination check](combination_checks.py.md) when the newest design has none.

## Rows added on 25 December 2026

- *LTHA members* shows the [elastic member check](../linear_time_history/member_check.py.md) of each member group and the elastic drift. It is `NOT RUN` until that check has used the newest bar design.
- *Sizes and bars of M0 to M6* compares the saved designs of the layouts in the same folder. It is `REVIEW` when they differ, see [common bars](common_design.py.md).

## Wall shear in nonlinear runs, 26 December 2026

NBC 105:2025 Annex A §5.2 limits the wall shear of the bar design, where the earthquake forces are divided by the ductility factor. A nonlinear run gives the full force. The project judges it by [ACI 318-25](../nonlinear_time_history/aci_wall_shear.py.md). So a run with the ACI check shows the Annex A value as `REVIEW`, never as `FAIL`. Runs saved before the ACI check keep the earlier rule.

A design with [steel plates in the walls](../nonlinear_time_history/wall_steel_plates.py.md) has one more row with the plate and its highest use.

## Main code and annex

Two clauses of NBC 105:2025 have the number 5.2. The table writes which one it means.

| Clause | Subject | Printed page |
|---|---|---|
| Main code §5.2, Table 5-1 | Seismic weight | p. 30 |
| Annex A §5.2 | Wall shear stress limit, 0.62√fck, and horizontal wall steel | pp. 76–77 |

## Other codes beside NBC 105:2025

| Row | Limit | Role |
|---|---|---|
| Steel plates in the walls | ANSI/AISC 341-22 Eq. H6-1 | Decides the plate, because NBC 105:2025 has no rule for it |
| Whole wall shear on the steel plate alone | The same equation, no concrete counted | Shows the second path of a pier above the IS concrete limit |
| Coupling beams by ACI 318-25 | 0.85 · 10√f'c (psi), diagonal bars | Side value |
| Walls and coupling beams, side reference | IS 16700 §8.5.8 | Side value, never a `FAIL` |

`code_uses(data)` works out these uses once from a saved bar design. The case check and the report of the common bars both read it, so the two can not differ. `V_kN` of a wall is the part of the concrete wall. The whole wall shear is `V_kN` times (1 + elastic share of the plate).
