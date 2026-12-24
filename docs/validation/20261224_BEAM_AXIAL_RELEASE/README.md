# Beams under a rigid floor

24 December 2026. Research evidence for the [beam axial release](../../source/components/model/beam_axial_release.py.md) used by the nonlinear building runs. It is not design approval.

## What was wrong

Rigid floor and rigid diaphragm are the same constraint. It holds the plan distance between all points of a floor. A concrete beam lengthens when it cracks and yields. Between two points of a rigid floor it cannot, so a fibre beam answers with compression that a real beam does not have. This compression makes the beam too strong and too stiff.

All nonlinear runs without the release have this error, and that includes every run started before the release was added on this date. In the M6 run the largest beam compression was 6,463 kN at 24.7 s. In M0, 2,411 of the 3,300 beam elements carried more moment than their strength without axial force, up to 2.44 times as much.

## One beam

A 600 × 800 mm beam, 6 m long, bent to 1.5 % rotation:

| Beam ends | Largest moment | Axial compression |
|---|---:|---:|
| Free to move apart | 736 kN·m | 0 |
| Held by a rigid floor | 1,915 kN·m | 5,080 kN |
| Rigid floor with the release, axial stiffness share 10⁻⁵ | 736 kN·m | close to 0 |

The [guide](../../source/components/model/beam_axial_release.py.md) lists the effect of other stiffness shares and the papers.

## M0 building

Kobe, XY, ULS, 0.005 s step, same steel, damping, hinges and code settings. Only the beams differ. Both runs to 5.00 s:

| Quantity | Held | Released | Change |
|---|---:|---:|---:|
| Peak storey drift X (%) | 0.315 | 0.364 | +16 % |
| Peak base shear X (MN) | 30.2 | 30.2 | +0 % |
| Peak roof displacement X (mm) | 243 | 222 | -9 % |
| Peak storey drift Y (%) | 0.624 | 0.603 | -3 % |
| Peak base shear Y (MN) | 41 | 38.8 | -5 % |
| Peak roof displacement Y (mm) | 484 | 413 | -15 % |
| Largest beam end moment (kN·m) | 2,711 | 1,612 | -41 % |
| Largest beam chord rotation (mrad) | 4.17 | 5.56 | +33 % |
| Largest column end moment (kN·m) | 5,771 | 4,365 | -24 % |
| Largest column chord rotation (mrad) | 1.18 | 1.31 | +11 % |

![Held and released beams in the M0 building](Beam_Release_Comparison.png)

The largest axial force in any released beam was 0.31 kN. No step was rejected in either run.

The member results change most. Released beams carry smaller moments and turn more, and the columns carry smaller moments. The drift shape also changes: in direction Y the largest drift moves from storey 8 up to storey 20, with less drift below storey 14 and more above it.

The peak base shear hardly changes over these 5 s. In the first 3.67 s it was 36 % lower in X and 29 % lower in Y with released beams, so a short window does not give the final difference. At 5 s the roof displacement in Y was still growing in both runs. The full runs of all layouts are repeated with released beams.

Drifts here are at the floor centre. The run report gives the drift at the floor edges, which includes the twist of the floor and is higher.

Repeat the comparison:

```powershell
python -m docs.validation.20261224_BEAM_AXIAL_RELEASE.compare_beams "<held run>" "<released run>" "<output folder>"
```

## What stays

- A real slab gives a beam some restraint. The released beam is the low side for beam strength and the held beam the high side.
- The published papers use the same idea but give no number for the soft stiffness. 10⁻⁵ comes from the beam test above.
