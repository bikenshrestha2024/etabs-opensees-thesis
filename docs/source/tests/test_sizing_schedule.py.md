# Tests of the sizing schedule

The same steel tube can lie outside the X limits and inside the inverted-V limit. Test both, preserve separate wall flags and keep the scope of the ordinary totals explicit.

[Test](../../../tests/test_sizing_schedule.py) · [Module](../components/nbc105/sizing_schedule.py.md)

- The Members sheet names the governing member of each storey with its forces, cover and steel.
- A size that is equal in all layouts is written once, and a different one is named with its layouts.
- The steel table lists every wall length and column size of a storey.
- A layout passes only when every combination passes and the drift is inside the limit. A missing limit state is `NOT RUN`.
- The Excel file has all sheets, and the Word file explains the walls with openings with the clause and page.
- The Studio button starts the same command.

```powershell
python -m pytest -q tests/test_sizing_schedule.py
```
- The grades of concrete and steel are listed, and a layout with its own grade is named.
- Slabs, joints and dampers are listed at the storey of their floor, with one governing row for each panel size.
