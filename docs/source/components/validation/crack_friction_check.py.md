# Crack friction check

[Source](../../../../components/validation/crack_friction_check.py) · [Test](../../tests/test_own_checks.py.md) · [Guide](../../../programs/MY_OWN_CHECKS.md)

One `E_SFI_MVLEM_3D` element of 1.0 × 1.0 × 0.3 m gets a prescribed vertical and shear strain. The crack first opens, then slides while it is pressed shut, then opens again. All strains are given, so the shear force comes straight from the material law and no iteration can hide or cause a jump.

`curve` returns shear against the added strain. `jump` halves the interval with the largest change 30 times. When a finite force change remains over a strain of about 1e-14, the force is discontinuous.

Materials: the PEER 2015/12 wall card of the project, with crack friction 0.8 and dowel factor 0.01. Friction 0 and 0.4 are comparisons, not recommendations.

| Friction | Shear before, kN | Shear after, kN | Jump, kN |
|---|---:|---:|---:|
| 0 | −271 | −271 | 0 |
| 0.4 | 624 | 140 | 484 |
| 0.8 | 1,357 | 140 | 1,217 |

**Source of the jump.** `FSAM::InterLocker_improved` limits the friction stress while the crack is in compression and sets it to zero when the stress normal to the crack becomes zero or tension ([OpenSees FSAM.cpp](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/nD/FSAM.cpp)).

## Effect on the shear of a pier

`shear_stress` pushes one pier of the building to both sides while its top stays level. The pier is 2.4 m long and 2.3 m high, with 572 mm of M45 concrete beside the plate, Fe500 bars of 1.05% both ways and 6 MPa of compression.

| Friction | Shear at an angle of 0.05% | At 0.10% |
|---|---:|---:|
| 0.35 | 4.82 MPa | 8.20 MPa |
| 0.5 | 4.86 MPa | 9.08 MPa |
| 0.8, wall card | 6.22 MPa | 11.80 MPa |
| 1.0 | 6.22 MPa | 11.80 MPa |

Orakcal, Massone and Ulugtekin (2019), [doi:10.1186/s40069-019-0365-9](https://doi.org/10.1186/s40069-019-0365-9) (L332), p. 19, advise 0.5 for real walls. The runs of M1 reach an angle of 0.08%. There 0.5 lowers the shear by about 22%. The card keeps 0.8, so that all wall values come from one source.

The pier carries more than the 5 MPa that ACI 318-25 allows for M45. The material alone therefore shows no shear failure at this level, and the [ACI check of the run](../nonlinear_time_history/aci_wall_shear.py.md) has to decide.

**Limit.** One element shows that the jump exists. It does not show how much it matters in a building. The size depends on the strain path.
