# Beam axial release under a rigid floor

[Source](../../../../components/model/beam_axial_release.py) · [Tests](../../tests/test_beam_axial_release.py.md) · [Runner](../nonlinear_time_history/damped_outrigger.py.md)

## The problem

Rigid floor and rigid diaphragm are two names for the same constraint. The model has one for each of its 25 floors. It keeps the distance between all points of a floor in plan. Rigid links are different: they join the coupling beams to the wall edges.

A concrete beam becomes longer when it cracks and when its bars yield (Fenwick and Megget 1993; Peng et al. 2011). A fibre beam shows this too. When both ends sit on a rigid floor the beam cannot grow, so the model answers with compression. That compression is not in the real beam, and it raises the bending strength. Barbagallo et al. (2020) described this error for fibre models of RC frames.

## The fix

The published remedy is an axial buffer: a zero-length element at one beam end with a very low axial stiffness and high shear and bending stiffness (Barbagallo et al. 2020, 2022; Bruschi and Quaglini 2024). Tura et al. (2026) put the axial release at the middle of the beam. Sun et al. (2023) used a release in the model of a tested ten-storey building.

This module puts the soft part inside the beam element, as a sixth integration point at mid-length. The first five points stay the Gauss-Lobatto points used before. A force-based beam adds the flexibility of its points, so the soft point acts in series with the rest, as a separate buffer does. It needs no extra node or element. On one beam both forms gave the same response, and this one needed about 30 % fewer iterations.

| Setting | Meaning |
|---|---|
| `1e-5` | Start value. The axial stiffness is 0.00001 of E A / L |
| `1e-3`, `1e-2` | For sensitivity runs |
| `1` | Beams held by the floor, as in all runs before 24 December 2026 |

## Why 0.00001

The papers read give no number. The start value comes from a test on one beam, 600 × 800 mm and 6 m long, pushed to 1.5 % rotation. The column shows the largest moment difference from a beam with free ends.

| Axial stiffness share | Difference in moment |
|---|---|
| 0.000001 | 0.00 % |
| 0.0001 | 0.31 % |
| 0.001 | 3.0 % |
| 0.01 | 27 % |
| 0.05 | 81 % |

With free ends the beam reached 736 kN·m without axial force. Held by the floor it reached 1,915 kN·m with 5,080 kN of false compression.

## Limits

- A real floor gives some restraint, so a real beam carries a little compression. The released beam carries almost none. It lies on the low side for beam strength, and the held beam on the high side.
- The beam axial force of a released model is close to zero. Use the [floor force recorders](../nonlinear_time_history/full_recorders.py.md) for forces that pass through the slab.
- All braces and dampers of the outriggers end on rigid floors. The chord force of an outrigger passes through the floor constraint, with and without the release, so the outrigger works as before. The beams on its line show no axial force. Take the chord force from the horizontal parts of the brace and damper forces.
- Bending, shear and torsion stiffness do not change.

## References

- Barbagallo F., Bosco M., Marino E.M., Rossi P.P. (2020). On the fibre modelling of beams in RC framed buildings with rigid diaphragm. Bulletin of Earthquake Engineering 18(1), 189–210. https://doi.org/10.1007/s10518-019-00723-z (abstract and citing papers read, full text not available here)
- Barbagallo F., Bosco M., Licciardello E., Marino E.M., Rossi P.P. (2022). Design of steel exoskeleton equipped with BRBs for seismic upgrading of RC frames. The Open Construction & Building Technology Journal 16, e187483682201060. https://doi.org/10.2174/18748368-v16-e2201060 (section 2.1 read)
- Bruschi E., Quaglini V. (2024). Assessment of non-linear analyses of RC buildings retrofitted with hysteretic dampers according to the Italian building code. Applied Sciences 14(7), 2684. https://doi.org/10.3390/app14072684 (section 4 read)
- Tura C., Orakcal K., Gullu M.F., Ilki A. (2026). A new layered shell model for reinforced concrete walls I. Bulletin of Earthquake Engineering 24(1), 43–92. https://doi.org/10.1007/s10518-025-02148-3 (section 4.1 read)
- Sun L. et al. (2023). Nonlinear modeling of the ten-story RC building structure of 2015 E-Defense shaking table tests. Bulletin of Earthquake Engineering 21(15), 6647–6666. https://doi.org/10.1007/s10518-022-01611-9
- Kim J.H. et al. (2023). Effect of beam elongation phenomenon on lateral load resistance of RC frame. Journal of Building Engineering 65, 105764. https://doi.org/10.1016/j.jobe.2022.105764 (abstract only)
- Fenwick R.C., Megget L.M. (1993). Elongation and load deflection characteristics of reinforced concrete members containing plastic hinges. Bulletin of the New Zealand Society for Earthquake Engineering 26(1), 28–41. https://doi.org/10.5459/bnzsee.26.1.28-41 (abstract only)
- Peng B.H.H. et al. (2011). Elongation of plastic hinges in ductile RC members: model development. Journal of Advanced Concrete Technology 9(3), 315–326. https://doi.org/10.3151/jact.9.315 (abstract only)
