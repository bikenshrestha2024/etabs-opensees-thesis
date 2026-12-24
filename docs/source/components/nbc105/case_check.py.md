# NBC 105 result check

[Source](../../../../components/nbc105/case_check.py) · [Run all checks](../model/run_all_checks.py.md) · [Reinforcement design](reinforcement_design.py.md)

Reads the newest finished runs of one export and writes a table of value, limit, clause and result.

```powershell
python -m components.nbc105.case_check "<export>"
```

| Checked | Clause of NBC 105:2025 |
|---|---|
| Storey drift of static, spectrum and nonlinear runs | 5.5.3 |
| Static method allowed for ULS | 3.2.1 |
| Modal mass, spectrum base shear | 7.3, 7.5 |
| Bars of beams, columns, joints, walls and coupling beams | Annex A 4 and 5 |
| Wall shear and coupling-beam rotation of nonlinear runs | Annex A 5.2, PEER TBI |
| Number of earthquake pairs with a full nonlinear run | 9.3.2.1 |

Give several exports and `--compare Layouts.csv` to set them side by side.

`REVIEW` marks a partial record, a value that an older run did not record, or a point that needs judgement. `NOT RUN` marks a missing result. The table is a screen. The engineer decides on acceptance.

The command reports the checks available for a single export. For a cross-layout comparison with per-case file checks use [Linear comparison](../model/linear_layout_matrix.py.md).


NBC 105:2025 Annex A decides `PASS` or `FAIL` for walls (§§5.1–5.7) and coupling beams (§5.5). The IS 16700 §8.5.8 shear limit is a side reference. It is always `REVIEW`, never `FAIL`, because NBC 105 does not contain that limit. A design saved before 24 December 2026 keeps the IS flag in its reason. The table ignores it there too.

## Coupling beam comparison

The Annex A §5.2 wall ceiling on a beam is a project sensitivity reported as REVIEW. Anchorage and axial interaction require separate checks. A missing bar selection still fails the §5.5 section check. §5.5 sets no maximum shear stress for a coupling beam. The count above the IS §8.5.8 limit stays visible as a side reference.
