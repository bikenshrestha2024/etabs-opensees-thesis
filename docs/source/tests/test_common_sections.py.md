# Tests of the current common sections

[Test](../../../tests/test_common_sections.py) · [Module](../components/model/common_sections.py.md)

- A model with the current sections has no difference.
- An older brace, a different wall or slab, another concrete or another damper is named.
- The common brace is a round tube without ribs. The ribbed tube is known only as the former brace.
- A nonlinear run, the damper sizing and the shared linear study refuse an older building and write nothing.
- The brace places that dampers replace are not counted.
- The study check names every layout that differs and the command ends with exit code 1.
- A model that cannot be read is named.
- No new module may type the name of an older study. The modules that read closed studies are listed, and the list may only become shorter.
- The layout list of the GUI and Studio shows the result.

```powershell
python -m pytest -q tests/test_common_sections.py
```
- A model without the steel plates of the walls, or with another thickness, is named. The part above a door needs none.
- A layout with the current sections gets its Studio groups and scripts. A damped layout needs its damper review first, and an older study gets none.
- The list of modules that read closed studies includes four `net20` checks of the study with 480 mm beams and 28 mm plates.
