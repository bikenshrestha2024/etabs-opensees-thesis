# Damper sizing

[Source](../../../../components/sections/damper_sizing.py) · [Test](../../tests/test_damper_sizing.py.md) · [Damper study](../../../../tools/kobe_recovery/inverted_design.py.md)

Compares the force and stroke of the fluid viscous dampers with their rating. It uses the reduced study of eight motion pairs and saved nonlinear runs.

For saved runs the reader checks one row per assigned damper, the motion and
direction, finite nonnegative peaks, and each recorded device type and source
frame. When a completion gate gives the state count, each device must have
that many samples including time zero. Older three-column tables without a
gate only support tag and peak checks. The displacement channel measures
relative terminal motion. The stroke comparison uses it as a proxy.
Manufacturer qualification and actual piston travel remain open.

```powershell
python -m components.sections.damper_sizing "<layout folder>" "<output folder>" --run "<nonlinear run folder>"
```

The reinforcement design runs it too and writes `Damper_Sizing.csv` for M2, M4 and M6. It takes the newest finished nonlinear run inside the export. **Run all checks** in the GUI and both Studios includes it.

| Value | Rule |
|---|---|
| Piston speed | v = (F / Cd)^(1/α) from the recorded force. The recorded end speed also holds the movement of the series spring, so it is not used |
| Design force | 1.15 × Cd × (1.3 v)^α |
| Design stroke | 1.3 × peak stroke + 10 mm |
| Rating | 3,000 kN and 125 mm |
| Storey | `force_storey` and `stroke_storey` name the storey of each largest value. M6 has dampers in storeys 13 and 25, and the two values can come from different storeys |
| Pull in the beam | horizontal part of one leg in each half of the beam, with one leg pushing and the other pulling |
| Vertical force at the foot | vertical part of one leg |

With α = 0.4 the two force margins together are 1.15 × 1.3^0.4 = 1.28. A check of 0.80 therefore means: recorded force 1,869 kN, design force 2,387 kN, rating 3,000 kN (M6 Chi-Chi XY, storey 25). The damper itself reaches 0.62 of its rating in that run.

The margins, rating and spare travel are the project assumptions of the damper study. NBC 105:2025 has no damper rule, and a maker must confirm the values. Temperature, fatigue, pins, clevises and anchor plates are not checked.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.
