# Tests of the member strengths

[Test](../../../tests/test_member_strengths.py) · [Module](../components/nbc105/member_strengths.py.md)

- The table shows the same confined strength and crushing strain as the sections of the nonlinear model.
- Cube, design and cylinder strength are named separately.
- The web of a wall has no confined value. A pier without end bars has no confined end.
- The range covers every hoop layout of one size.
- Hoops add ductility, and the bent section reaches its design moment.
- A bar never goes past a tension strain of 0.05.
- The Excel file, the Word file and the size page of the GUI and both Studios carry the tables.

```powershell
python -m pytest -q tests/test_member_strengths.py
```

It also checks that a section with saved bar places is bent with those places.
