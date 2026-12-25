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
| Active braces of M1, M3, M4, M5 and M6 | SHS 350 × 350 × 16 mm with four 90 × 14 mm ribs, inverted V |
| Core walls and coupling beams | 600 mm |
| Slab | 140 mm |
| Concrete | M45 |
| Dampers of M2, M4 and M6 | Cd 5,200 kN(s/m)^0.4, α 0.4, K 362,478 kN/m for each leg |

The older set with 400 × 400 × 16 mm braces was 3 to 5% over the buckling strength in M3, M4 and M5. It is kept for reference and shows as `OLD SECTIONS`.

The models of M2, M4 and M6 still list their former brace section at the places of the dampers. The linear and nonlinear builders leave these members out, so the check does not count them.

Change the list only together with new gravity, ESM and MRSM checks of all seven layouts.
