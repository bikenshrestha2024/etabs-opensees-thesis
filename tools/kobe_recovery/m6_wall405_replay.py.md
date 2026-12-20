# Wall 405 in the shared XY building

The recorder stores the eight section deformation components at each of four points on each of ten wall panels. Replay the three membrane components at each point of the five confined panels. The concrete layer is centred through the thickness. Compare its stress just before the commit with the stress after refreshing the resisting force at the same strain. A second native plane-stress element checks the committed stress and the two FSAM crack directions.

Each boundary layer contributes a change in resisting force obtained from the four Gauss points using the membrane strain matrix. Local axes point west and up. The reported global vertical solver residual has the opposite sign to the internal force change. Sum contributions of adjacent panels before comparison. A missing equation owner or an unrecorded panel is never treated as a zero measured residual.

## Reproduction

From the repository, use the project OpenSeesPy interpreter and replace STUDY with the private M6_Edge_Kobe folder. Each run writes a new file in Load_Path/Law. Archive the prior receipt first for a repeat at the same endpoint.

```
python -m tools.kobe_recovery.m6_wall405_replay STUDY revised 2.4 --ramps 0 5 10
python -m tools.kobe_recovery.m6_wall405_replay STUDY XY 2.8015625
python -m tools.kobe_recovery.m6_wall405_replay STUDY YX 2.9
```

The shared XY history covers 241 accepted samples through 2.40 s. The original static strain history was absent. Three initializations used the first strain directly, or five or ten proportional increments to reach that state. The matches below were unchanged. This checks sensitivity to approximate initialization. It does not restore the building state or reproduce rejected trial strains.

| Time (s) | Panel | Crack activation at point | Node | Resisting change Z (kN) | Assembled residual Z (kN) |
|---:|---:|---|---:|---:|---:|
| 2.13 | 118473 | First, 2 and 3 | 18663 | −1.443427 | +1.443427 |
| 2.28 | 118473 | Second, 4 | 18660 | +29.216465 | −29.216465 |
| 2.32 | 118473 | Second, 3 | 18663 | +67.767809 | −67.767809 |

The largest absolute sum of the measured and predicted signed terms was 2.05 × 10⁻¹¹ kN or less. Further events at 2.35 and 2.36 s did not own the largest free force. At 2.38 s the leading residual at 125 has no matching wall 405 jump. The original XY boundary histories last showed a change above the 0.000001 kN filter at 2.75 s. The original YX history showed none through 2.90 s. Neither archive records the individual equation owner for an accepted residual. These observations identify one source of imbalance, without assigning the later building stop to wall 405.

See the [FSAM implementation](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/nD/FSAM.cpp), the [roof cut](m6_layer_replay.py.md) and [opening replay](m6_jambs.py.md). No input or running analysis is modified.
