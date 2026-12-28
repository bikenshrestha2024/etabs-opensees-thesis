# shell_actions.py — wall and slab shell resultants for gravity, ESM and MRSM

The recorder refreshes reactions before each capture. It averages four-point responses in blocks of up to 512 shells using float64. Each shell keeps its original point order and eight local components. Other valid point counts use individual means. Missing or malformed results remain unavailable. The block size only limits temporary storage.

**Python source:** [components/shared/shell_actions.py](../../../../components/shared/shell_actions.py)
**Callers:** the generated gravity runner (`components/gravity/runner_source.py`), the generated ESM case runner
(`components/equivalent_static/calculation_and_gui.py`) and `components/response_spectrum/model_analysis.py`.
**Status:** solver output for wall and slab force maps; not design, not ETABS equivalence, not code acceptance.

## What it adds

Frame members have axial, shear, torsion and moment from [member_actions.py](member_actions.py.md). Walls and slabs are
ShellMITC4 elements, and until now no run wrote their internal forces. This module writes, per shell element, the
eight section resultants of `ElasticMembranePlateSection`:

| Resultant | Meaning (element local axes) | Unit |
|---|---|---|
| Nxx, Nyy, Nxy | membrane forces (in a wall: horizontal, vertical, in-plane shear flow) | kN/m |
| Mxx, Myy, Mxy | plate bending and twisting moments | kN m/m |
| Vxz, Vyz | transverse (out-of-plane) shear | kN/m |

Files per case: `<prefix>_Shell_Actions.csv` (one row per shell: tag, category WALL/SLAB/INCLINED, nodes, centroid,
area, local axes e1 and e3, eight resultants) and `<prefix>_Shell_Actions_Index.json` (schema `shell-actions-v1`,
peaks by category, missing elements).

Prefixes: gravity `Gravity_<profile>`; ESM `NBC105_ESM_<case>` (signed increment over the gravity state);
MRSM `<state>_<axis>_<E0|Eplus|Eminus>` (CQC envelope of each resultant, NBC 105:2025 §7.5 scale applied).

## Method

`eleResponse(tag, 'stresses')` returns the eight resultants at each of the four Gauss points; the value written is
their mean (element centre). `capture_resultants` first calls `ops.reactions()`: after a Linear-algorithm solve the
element's stored section state is not refreshed, and the response reads zero (found while testing).
Local axes follow `ShellMITC4::computeBasis` in the OpenSees source; for a wall panel numbered counter-clockwise from
the bottom left, e1 runs along the wall and e2 up it.

## Limits

- One bilinear element carries shear exactly only in the weak (nodal) sense. The centre shear flow of a single coarse
  element can differ from statics (test: 17.4 against 20 kN). Use pier cuts (launcher 44) for wall shear totals.
- MRSM envelopes are per resultant and not simultaneous.
- Element-centre values; peaks at wall ends and openings are under-read on a coarse mesh.

## Tests

`tests/test_shell_actions.py`: a vertical panel whose mean vertical flow carries the applied 100 kN exactly, and whose
shear flow is within 15 % of statics; slab category and file output.

## Floor element

`FLOOR_SHELL` is `ShellDKGQ`. Every analysis builds the floors with it since 26 December 2026.

`ShellMITC4` stays straight between two nodes and has a stiff transverse shear. A beam piece of 1.5 m bends between the same nodes, so the 140 mm slab acted as a second beam. The [test](../../tests/test_floor_shell.py.md) loads a fixed 6 m beam with a slab on both sides:

| Floor element | Mesh | Load taken by the slab, cracked beam | Yielded beam | Jump of the beam moment at a node |
|---|---:|---:|---:|---:|
| `ShellMITC4` | 1.5 m | 37% | 81% | 263 of 605 kNm |
| `ShellMITC4` | 0.19 m | 0% | 3% | 0 |
| `ShellDKGQ` | 1.5 m | 1% | 9% | 0 |

A finer mesh of the old element gives the same answer as the new element on the present mesh. The new element costs no more time.

In M1 the periods grow by 0.4%. The mean beam shear under gravity grows by 36% and the mean beam moment by 15%. In the earthquake runs before this date the slab carried 1,830 of the 3,020 kN with which a brace pair pulled at the beam above it. Those runs stay as an archive. Their beam forces, and whatever depends on them, are not valid for a decision.

Earlier mesh studies compared periods, which hardly change, and not the beam forces.

### Mesh of 1.5 m

Three by three bays of 6 m with the beams 550 × 1,000 mm (0.35 of the uncracked stiffness), the slab of 140 mm (0.25) and 10.5 kN/m² on the floor. Middle span of an inner beam, as a part of the result on a 0.25 m mesh:

| Floor element | Cell | Moment at the column centre | At the column face | At mid-span | Shear at the column | Shear 1.5 m away |
|---|---|---:|---:|---:|---:|---:|
| `ShellDKGQ`, used | 1.50 m | 0.95 | 0.96 | 1.09 | 0.94 | 1.16 |
| `ShellDKGQ` | 0.75 m | 0.99 | 0.98 | 1.02 | 0.99 | 1.09 |
| `ShellMITC4`, before | 1.50 m | 0.59 | 0.79 | 0.84 | 0.34 | 0.42 |
| `ShellMITC4` | 0.75 m | 0.93 | 1.03 | 1.00 | 0.82 | 0.90 |

Both elements reach the same forces on the fine mesh (120 kNm and 95 kN at the column). `ShellDKGQ` is within 6% of them with the mesh of the model, `ShellMITC4` was 41% to 66% too low. The design takes the moment at the column face, where 4% is missing: 2.5 kNm here, which is less than 0.5% of the bending strength of the beams. The beam bars are therefore chosen for 0.5% more moment (`MESH_MOMENT` in [reinforcement_design](../nbc105/reinforcement_design.py.md)). Mesh and lateral forces were studied on [21 December](../../../validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md).

### What the papers say

| Paper | What it says | Read |
|---|---|---|
| Batoz and Ben Tahar (1982), Evaluation of a new quadrilateral thin plate bending element, Int. J. Numer. Methods Eng. 18, 1655-1677, [doi:10.1002/nme.1620181106](https://doi.org/10.1002/nme.1620181106) | The deflection along each side of the DKQ element is a cubic curve (item 3, p. 1659). With two nodes removed the element becomes the classical beam element (item d, p. 1660). So the slab edge bends exactly like the beam on the same nodes. In low order elements with transverse shear, the shear terms are larger than the bending terms by the order of (length/thickness)² (p. 1658). | pp. 1655-1662 |
| Lu et al. (2017), A high-performance quadrilateral flat shell element for seismic collapse simulation of tall buildings, J. Earthq. Eng. 22, 1662-1682, [doi:10.1080/13632469.2017.1297269](https://doi.org/10.1080/13632469.2017.1297269) | Reports DKQ as free of locking and joins DKQ shells directly to beam elements. `ShellMITC4` normally needed extra embedded beams for that. | selected passages |
| Bathe and Brezzi (1987), A simplified analysis of two plate bending elements: the MITC4 and MITC9 elements | Proves that MITC4 converges as the mesh becomes finer. It gives no statement for one coarse cell beside a beam. | selected passages |
| Jiang, Usmani and Li (2014), Modelling of steel-concrete composite structures in fire using OpenSees, Adv. Struct. Eng. 17, 249-264, [doi:10.1260/1369-4332.17.2.249](https://doi.org/10.1260/1369-4332.17.2.249) | Couples MITC4 slabs to beams with rigid links, on a finer mesh (30 × 18 cells in one test floor). | selected passages |
| Feng et al. (2020), Numerical simulation and parametric analysis of precast concrete beam-slab assembly based on layered shell elements, Buildings 11, 7, [doi:10.3390/buildings11010007](https://doi.org/10.3390/buildings11010007) | Layered shells for the slab beside fiber beams. | selected passages |
| Masoudi and Khajevand (2020), Revisiting flexural overstrength in RC beam-and-slab floor systems, Bull. Earthq. Eng. 18, 5309-5341, [doi:10.1007/s10518-020-00907-y](https://doi.org/10.1007/s10518-020-00907-y) | Slab bars raise the bending strength of the beams, more with larger rotation and fewer beam bars. | selected passages |

The papers do not describe this exact case, a coarse MITC4 cell beside a flexible beam. The cause is concluded from the two shape functions and shown by the test above. For our slab the length is 1.5 m and the thickness 0.14 m, so (length/thickness)² is 115.

The slab stays elastic in the earthquake runs. The extra beam strength from slab bars (Masoudi and Khajevand) is not in the model and is an open point for the check of strong columns and weak beams.
