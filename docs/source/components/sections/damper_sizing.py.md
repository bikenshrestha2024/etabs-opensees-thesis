# Damper sizing

[Source](../../../../components/sections/damper_sizing.py) · [Test](../../tests/test_damper_sizing.py.md) · [Damper study](../../../../tools/kobe_recovery/inverted_design.py.md)

Compares the force and stroke of the fluid viscous dampers with their rating. It uses the reduced study of eight motion pairs and saved nonlinear runs.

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
| Pull in the beam | horizontal part of one leg in each half of the beam, with one leg pushing and the other pulling |
| Vertical force at the foot | vertical part of one leg |

The margins, rating and spare travel are the project assumptions of the damper study. NBC 105:2025 has no damper rule, and a maker must confirm the values. Temperature, fatigue, pins, clevises and anchor plates are not checked.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.
