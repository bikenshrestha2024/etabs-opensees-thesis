# Steel plates inside the concrete walls

[Source](../../../../components/nonlinear_time_history/wall_steel_plates.py) · [Shear rule](aci_wall_shear.py.md) · [Run checks](wall_coupling_checks.py.md) · [Designed bars](designed_reinforcement.py.md) · [Tests](../../tests/test_wall_steel_plates.py.md) · [Review note with results](../../../../REVIEW_MAIN/09_ENGINEERING_QA/08_WALL_STEEL_PLATES/README.md) · [Independent comparison](../../../validation/R90_PLATE_REVIEW.md)

In the nonlinear runs the walls carry more shear than ACI 318-25 Appendix A allows for reinforced concrete. More horizontal bars do not help, because the concrete limit governs. A steel plate in the middle of the wall adds shear strength without a thicker wall and without a higher concrete grade. It is the same idea as the ribs on the steel braces, with the same steel, fy 345 MPa.

## How to use it

The thickness is chosen once, when the models are built: `components.model.core_trial … --wall-plate-mm 25`. Every wall pier of the exported model then holds `steel_plate_m`. The coupling beams have no plate. All other tools read this one value, so a plate cannot be in one analysis and missing in another.

| Place | What the plate does there |
|---|---|
| Gravity, periods, ESM, MRSM, elastic histories | One elastic plate element on the nodes of each wall panel. Its weight and mass count |
| Bar design | The model shares each wall force between concrete and plate. The bars are designed for the concrete part and the plate is checked for its own part |
| Common design | All seven layouts must have the same plate, or the design stops |
| Nonlinear runs | One yielding plate element for each wall panel. The run stops if model and design disagree |
| Reports, GUI, both Studios | The plate is listed with the wall size, and the wall shear is judged by the plate |

A nonlinear run

1. adds one plate element to every wall panel of a pier, also beside the coupling beams,
2. counts the plate in the pier shear, the storey shear and the energy of the run,
3. saves the plate part of the shear, and the peaks of its forces and strains,
4. checks the shear against the plate.

## The rule

| Step | Rule | Place |
|---|---|---|
| Strength | Vn = 0.6 Asp Fy, φ 0.90. The concrete is not counted | ANSI/AISC 341-22 Eq. H6-1, printed p. 9.1-126 |
| Demand | 1.3 times the mean of the records | ASCE/SEI 7-22 Eq. 16.4-1, p. 190 |
| Least plate | 10 mm | ANSI/AISC 341-22 §H6.4a, printed p. 9.1-125 |
| Concrete cover of the plate | 100 mm each side, bars at least 0.25% both ways, studs or ties | ANSI/AISC 341-22 §H6.5c, printed p. 9.1-126 |

The mean stress over the wall may reach 0.9 × 0.6 × 345 × t / (600 × 1.3). That is 6.7 MPa for 28 mm. A wall passes with the plate alone or with the reinforced concrete alone. The two strengths are never added.

The 2022 edition replaced the 2010 one here on 26 December 2026. The formula, φ and the concrete cover are the same. §H6.1 and §H6.6c, printed pp. 9.1-124 and 9.1-127, ask for steel or composite members along the edges of the plate. This model has none, so the supervisor has to accept that use of the rule. EN 1998-1:2004 §7.11, printed pp. 186-187, has rules for the same kind of wall.

## Papers

| Paper | What it gives here |
|---|---|
| Wang X. et al. (2024), Buildings 14(7), 1972, [doi:10.3390/buildings14071972](https://doi.org/10.3390/buildings14071972), read in full | Three tests of a plate cast between concrete panels. The yield shear is 22 to 44% above the plate-only rule (p. 10), so the rule is on the safe side |
| Li et al. (2025), Buildings 15(2), 291, [doi:10.3390/buildings15020291](https://doi.org/10.3390/buildings15020291), read in full | Advised steel ratio of a central plate 3.96 to 5.28% (p. 17), so 24 to 32 mm in a 600 mm wall. More plate gives more strength and less ductility |
| Wang K. et al. (2022), Materials 15(1), 182, [doi:10.3390/ma15010182](https://doi.org/10.3390/ma15010182), read in full | Outer plates with concrete between them. The web plate takes 55 to 85% of the shear. AISC 341 is more than 20% on the safe side |
| Wang Y. et al. (2022), Structures 38, 279-291, [doi:10.1016/j.istruc.2022.01.091](https://doi.org/10.1016/j.istruc.2022.01.091), read in full | Background. Its steel is outside the concrete |
| Çıtıpıtıoğlu and Balkaya (2026), Buildings 16(24), 5131, [doi:10.3390/buildings16245131](https://doi.org/10.3390/buildings16245131), read in full | Checks the wall element family of this project against a building test. Without a plate |

No published OpenSees model was found that puts a plate into this wall element. The model below is therefore checked by hand values.

## Model

| Part | OpenSees command | Reason |
|---|---|---|
| Steel | `J2Plasticity`, E 200 GPa, ν 0.3, fy 345 MPa, no hardening | Yields under shear and vertical stress together |
| Section | `PlateFiber`, `LayeredShell` with 3 layers | Bending out of the plane is small |
| Element | `ASDShellQ4` with `-noeas -drillingNL` | Same four nodes as the wall panel, so steel and concrete move together |

[OpenSees ASDShellQ4](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html). The wall panels hold the in-plane rotation of the nodes. Most shells tie that rotation to the shear strain with an elastic stiffness, which never yields. One panel of 0.4 × 1.5 m at a shear strain of 0.8% then gives

| Element | Shear over hand value fy/√3 × area |
|---|---:|
| `ShellMITC4` | 1.77 |
| `ASDShellQ4`, default | 1.22 |
| `ASDShellQ4 -drillingNL`, hardening 0.3% | 1.19 |
| `ASDShellQ4 -drillingNL`, no hardening | 1.00 |

Leaving out the hardening is on the safe side.

A pier of 2.0 × 2.3 m held against rotation at its top gives 8.3 MN for a 20 mm plate alone. The hand value 0.6 Fy Asp is 8.28 MN. Inside the wall, under vertical load and bending, the plate still carries 85 to 90% of it. φ 0.90 covers that.

## Thickness

The first trial had 30 mm in storeys 1 to 5, 20 mm in storeys 6 to 15 and none above. M1 ran through Kocaeli, Chi-Chi and Loma Prieta, the three hardest records. The mean of the three gave

| Check, highest use | Without plates | 30 and 20 mm |
|---|---:|---:|
| All walls of a direction, 50 checks | 1.76, 16 above 1 | 0.95, none above 1 |
| Single piers, 225 checks | 1.95, 49 above 1 | 1.39, 6 above 1 |

Four of the six piers stand in storey 16, just above the end of the plate. A plate that ends hands its shear to the bare wall at once. The other two were at 1.01 and 1.06 in storeys 6 and 7, where the plate changes size. The thickness that each storey needs was 18 to 26 mm in storeys 1 to 11. So the plate runs over the full height in one thickness. That also keeps one size per member in M0 to M6.

The second trial had 25 mm at every storey. M1 ran through Kobe with it. All 50 checks of whole walls passed, with 0.98 as the highest. Eight of 225 single piers reached 1.04 to 1.14 in this record. The mean of the records decides, so the other records were added: the plated runs where they exist, and else the runs without plates times the rise that the plate caused in the four records with both runs, 1.05 for piers and 1.14 for whole walls. That estimate for seven records gave

| Highest use, mean of seven records | 25 mm | 28 mm | 30 mm |
|---|---:|---:|---:|
| Single piers, 225 checks | 1.06, one above 1 | 0.95 | 0.88 |
| All walls of a direction, 50 checks | 0.89 | 0.80 | 0.74 |

**One plate of 28 mm stands in every wall pier of M0 to M6.** The steel ratio is 4.7% of the wall, inside the range of Li et al. (2025). The eight earthquake runs of each layout replace this estimate.

## Steel at the pier corners instead of a plate

Angles or built-in sections at the corners of a pier were asked for as an alternative. They do not solve this problem.

- The check that failed is the **shear** of the piers and of whole walls. Bending passes with 0.73 as the highest use, and the wall end strains pass on average.
- ANSI/AISC 341-22 §H4.5a(a), printed p. 9.1-117, treats a concrete wall with steel at its edges. It gives the shear to the concrete wall, and the gravity and overturning forces to the edge steel together with the wall. So edge steel adds bending strength and no shear strength.
- More bending strength also lets the wall attract more shear before it yields.

The plate lies in the web and carries the shear itself (§H6.5b, Eq. H6-1, p. 9.1-126). It stays, and no corner angles are added. §H6.3b, p. 9.1-125, still asks for edge members beside the plate. That detail is open and listed under Limits.

## Elastic model

| Part | Value | Reason |
|---|---|---|
| Element | `ShellMITC4` with `ElasticMembranePlateSection` on the nodes of the wall panel | Same element as the wall |
| Stiffness | E 200 GPa, ν 0.3, full thickness | Steel does not crack. The concrete wall keeps the reduced stiffness of NBC 105:2025 §3.4, Table 3-1, pp. 18-19 |
| Weight | 7,850 kg/m³ less the concrete that the plate replaces | About 1.5 kN/m² for 28 mm |

`elastic_share` gives the force of the plate over the force of the concrete wall, from the two stiffnesses. For 28 mm in a 600 mm wall at ULS it is 0.51 for shear and 0.59 for axial force and bending. So the plate takes about a third of the whole wall force. `elastic_use` then checks the plate as a strip of steel:

- shear against 0.9 × 0.6 Fy × t × length, Eq. H6-1,
- axial force and bending against the plastic strength (N/Np)² + M/Mp ≤ 1, with the stress reduced for the shear by von Mises.

The second check is an engineering judgement on the safe side. AISC 341-22 asks only for the shear.

`require_no_plate` stops the [P25 study](../../../validation/P25.md) and the [quick comparison](../../../validation/R90_PLATE_REVIEW.md) on a model that already has the plate. They add their own plate to a model without one, so its weight and stiffness would count twice.

The wall forces used for the bars come from the concrete panels of the model. The part of the plate is left out there, because the plate has its own check. Concrete wall and plate together carry the whole force.

## Limits

- The bond is perfect. Buckling of the plate is not modelled, because the concrete on both sides holds it.
- The plate also carries vertical force and bending. This is part of the result and raises the wall shear.
- The edge members beside the plate that ANSI/AISC 341-22 §H6.3b asks for (p. 9.1-125) are not designed.
- Studs, splices and the crossing with the diagonal bars of the coupling beams need drawings and a check by the supervisor.
- Research model. Not a design approval.
