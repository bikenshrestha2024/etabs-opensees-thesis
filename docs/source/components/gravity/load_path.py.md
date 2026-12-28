# load_path.py: gravity loads from the floor to the supports

[Code](../../../../components/gravity/load_path.py) · [Tests](../../tests/test_load_path.py.md) · [Floor element](../shared/shell_actions.py.md#floor-element)

Every gravity pattern of a case is applied alone at its full value: self weight, floor finish, partition, walls on beams and live load. The check passes when

1. the 32 supports carry the whole load,
2. beams, braces and slab together bring the whole floor load to the columns and walls (each is measured on its own, the gap is below 0.5%),
3. the beam moment is the same on both sides of the mesh nodes inside a span (mean difference below 5% of the mean moment).

The slab part goes straight into the core walls beside it. The braces hold the outrigger beams from below, so they take a small part in the layouts with steel braces. Until 26 December, 22:40, the table counted that part as slab. Codex found it. A brace that holds a damper is not in the elastic model, so it brings nothing. The check stops when any other brace is missing.

`trace(payload)` works on the elastic model that is loaded in OpenSees. `main` builds the case and saves `09_SOFTWARE_DIAGNOSTICS/LOAD_PATH/Gravity_Load_Path.csv`. It runs in **Run all checks** with the gravity stage, in the GUI and in OpenSees Studio.

```powershell
python -m components.gravity.load_path <case folder>
```

Results of the current building on 26 December 2026, M1:

| Load | On the floor | Applied | At 32 supports | Beams bring | Braces bring | Slab brings |
|---|---:|---:|---:|---:|---:|---:|
| Self weight, slab 140 mm included | slab 3.50 kN/m² | 209,828 kN | 209,828 kN | 92% | 2.0% | 6% |
| Floor finish | 1.50 kN/m² | 18,000 kN | 18,000 kN | 85% | 1.4% | 14% |
| Partition | 1.50 kN/m² | 18,000 kN | 18,000 kN | 85% | 1.4% | 14% |
| Walls on beams | on the beams | 26,100 kN | 26,100 kN | 98% | 1.0% | 1% |
| Live load, all 25 floors | 4.00 kN/m² | 48,000 kN | 48,000 kN | 85% | 1.4% | 14% |

All seven layouts pass. The moment difference at mesh nodes is at most 0.7% in M1.

The load at a slab node goes to its beam and column through the stiffness of the model. The check does not replace the design of the slab, which is in [reinforcement_design](../nbc105/reinforcement_design.py.md).

### Partial floor assignments

The reported mean intensity divides the unfactored pattern by the meshed area of only its source floor objects. Repeated nodal contributions identify the same object once. Unresolved sources give an empty intensity. This changes the display only. Check roof and occupied levels separately in the U800 baseline.
