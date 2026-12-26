# Current common sections

[Source](../../../../components/model/common_sections.py) · [Test](../../tests/test_common_sections.py.md)

One list holds the sections that every layout M0 to M6 uses at every storey. Codex, Claude, the GUI, both Studios and the headless tools compare a study with this list, so nobody works on an older set without a warning.

```powershell
python -m components.model.common_sections "<folder with M0 to M6>"
```

The command prints one line for each layout. It ends with exit code 1 when a layout differs.

| Member | Section since 25 December 2026 |
|---|---|
| Columns | 1100 × 1100 and 1250 × 1250 mm |
| Beams | 480 × 1000 mm |
| Steel braces of M1, M3, M4, M5 and M6 | square hollow section 350 × 350 × 16 mm with one flat rib 84 × 15 mm along the middle of each face, inverted V. The rib was 90 × 14 mm until 26 December 2026 |
| Core walls and coupling beams | 600 mm |
| Steel plate in the middle of every wall pier, at every storey | 28 mm, fy 345 MPa. None in the coupling beams. Since 26 December 2026 |
| Slab | 140 mm |
| Concrete | M45 |
| Dampers of M2, M4 and M6 | Cd 5,200 kN(s/m)^0.4, α 0.4, K 362,478 kN/m for each leg |

The ribs and the thinner wall have the same steel area as the plain 350 × 350 × 20 mm tube used earlier on 25 December, 26,416 against 26,400 mm². Weight and stiffness stay the same, but the wall between corner and rib is only half as wide, so the brace may shorten more after buckling. The [guide of the buckling braces](../nonlinear_time_history/buckling_braces.py.md) gives the reason and the numbers. Dampers have no ribs.

The rib of 84 × 15 mm has exactly the steel of the 90 × 14 mm rib before it. It holds the face of the tube better, so the brace may shorten 9% more after buckling. `RIBS_MM` is the only place in the code that holds the size of the common rib.

The plates carry the wall shear of the earthquake records. Wall thickness and concrete stay as they were. The common bars are designed again with the plate in the model. The [guide of the wall plates](../nonlinear_time_history/wall_steel_plates.py.md) gives the rule, the sources and the numbers.

Older sets show as `OLD SECTIONS`. The plain 350 × 350 × 20 mm tube shortened too much in M1 under earthquake records. The 400 × 400 × 16 mm tube was 3 to 5% over the buckling strength in M3, M4 and M5.

The models of M2, M4 and M6 still list their former brace section at the places of the dampers. The linear and nonlinear builders leave these members out, so the check does not count them.

Change the list only together with new gravity, ESM and MRSM checks of all seven layouts.
