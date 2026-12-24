# Tests of the member design table

[Test](../../../tests/test_member_design_table.py) · [Module](../components/nbc105/member_design_table.py.md)

- Every member has forces, clear cover, steel area and percentage. Tension is positive in the solver, and the table splits it from compression.
- A failed member, a missing use or a steel percentage outside its limits is never shown as passed.
- Slabs, joints and dampers are in the same table, and a failed joint names its reason.
- The brace connection force and the length of the whole wall are listed.

```powershell
python -m pytest -q tests/test_member_design_table.py
```
