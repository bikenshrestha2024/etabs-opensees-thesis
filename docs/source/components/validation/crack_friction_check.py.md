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

**Limit.** One element shows that the jump exists. It does not show how much it matters in a building. The size depends on the strain path.
