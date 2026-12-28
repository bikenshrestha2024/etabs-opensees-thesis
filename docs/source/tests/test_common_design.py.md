# Tests of the common bars

[Test](../../../tests/test_common_design.py) · [Module](../components/nbc105/common_design.py.md)

- One layout alone gets the same bars as the ordinary design.
- Bars for two layouts, one with larger frame forces and one with larger wall forces, pass the combination check in both. The governing case names the layout.
- The raised force beside a brace stays in the combinations of the layout with the brace.
- The capacity shear of a beam uses the largest gravity shear of the layouts.
- The wall piers follow the time histories of every layout. With chosen bars, a pier that fails them is named.
- Every wall of the common design has the bars of `SAME_WALL_BARS`.
- A layout with another member size is refused.
- The comparison finds a changed bar, and the check table shows it.

```powershell
python -m pytest -q tests/test_common_design.py
```
