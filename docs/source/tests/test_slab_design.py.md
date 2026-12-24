# Tests of the slab design

[Test](../../../tests/test_slab_design.py) · [Module](../components/nbc105/slab_design.py.md)

- Moment coefficients, edge cases, spans and loads are read as IS 456:2000 Table 26, p. 91, needs them.
- A corner panel agrees with a hand calculation. Least steel governs a lightly loaded panel, and a thin slab fails by deflection.
- The plate solution gives the textbook deflection and moment of hinged and fixed plates.
- The plate also runs after an OpenSees solution in the same program, without special thread settings.
- Creep and shrinkage are added to the elastic deflection.

```powershell
python -m pytest -q tests/test_slab_design.py
```
