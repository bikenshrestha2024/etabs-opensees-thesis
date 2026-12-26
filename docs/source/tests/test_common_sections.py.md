# Tests of the current common sections

[Test](../../../tests/test_common_sections.py) · [Module](../components/model/common_sections.py.md)

- A model with the current sections has no difference.
- An older brace, a different wall or slab, another concrete or another damper is named.
- The brace area in the list is the area of the tube with its four ribs.
- The brace places that dampers replace are not counted.
- The study check names every layout that differs and the command ends with exit code 1.
- A model that cannot be read is named and stops no run.
- The layout list of the GUI and Studio shows the result.

```powershell
python -m pytest -q tests/test_common_sections.py
```
- A model without the steel plates of the walls, or with another thickness, is named. The part above a door needs none.
- A layout with the current sections gets its Studio groups and scripts. A damped layout needs its damper review first, and an older study gets none.
