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
| Gan, Lu and Wang (2008), 14th World Conference on Earthquake Engineering, Beijing, [paper 05-06-0059](https://www.iitk.ac.in/nicee/wcee/article/14_05-06-0059.pdf), no DOI, read in full | Sixteen tests with a plate and steel channels at both ends. Peak strength 62 to 112% above plain walls (p. 6). Studs hold plate and concrete together better than ties (p. 5) |
| Jiang, Xiao, Chen and Zhang (2019), Applied Sciences 9(14), 2820, [doi:10.3390/app9142820](https://doi.org/10.3390/app9142820), read in full | Eleven walls, six with a plate welded to steel sections at both ends. The short plated walls were about twice as strong as the plain ones (p. 22, Table 3 p. 24). The plate took 46 to 47% of the shear and the edge steel about 10% (Table 7, p. 28) |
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

## Plate and edge steel

Angles, channels or built-in sections at the edges of a pier were asked for as an alternative to the plate. They do a different job, and the wall needs both.

| Part | What it does | Source |
|---|---|---|
| Plate in the web | Carries the shear, 0.90 × 0.6 Fy Asp | ANSI/AISC 341-22 §H6.5b, Eq. H6-1, printed p. 9.1-126 |
| Steel along the edges of the plate | Holds the plate, takes its edge force and adds bending strength. No shear strength is counted for it here | §H4.5a(a), p. 9.1-117, §H6.2 and §H6.3b, p. 9.1-125, §H6.5d, p. 9.1-126 |
| Weld or bolts between both | Develop the shear strength of the plate on **all** edges, also around the doors | §H6.4e, p. 9.1-125, §H6.6c, p. 9.1-127 |
| Studs | Keep plate and concrete together and stop buckling | §H6.5c, p. 9.1-126, §H6.6d, p. 9.1-127 |

**Tests.** Gan, Lu and Wang (2008) tested 16 walls at half scale. Each had a plate and a steel channel at both ends, welded to the plate (Table 1). Against three plain walls the peak strength rose by 62 to 112%. None had a plate alone or edge steel alone, so the test does not separate the two. Studs worked better than ties (pp. 5 and 6). The plates were 4 and 6 mm thick and the steel was 2.8 to 5.7% of the wall. Here the plate alone is 4.7%. The authors also ask for joints to beams that can pass on the higher shear of such a wall (p. 6).

Jiang et al. (2019) tested six plated walls, again with steel sections in both ends (p. 4).

| Point | Test | Here |
|---|---|---|
| Shear strength | The parts of concrete, bars, edge steel and plate add up, Eq. 4 and 5, p. 26 | Plate alone **or** concrete alone, never added, so on the safe side |
| Edge steel | About 10% of the shear, Table 7, p. 28 | Not counted |
| Axial force N / (fc Ac + fy Ap), Eq. 1, p. 4 | At most 0.5 advised, pp. 23 and 32 | At most 0.33 in the design of M0 to M6, in the 2 m piers at the base, with 0.67 fck. 0.29 with 0.8 fck |
| Drift | About 1.0% at the end of the tests, then faster loss of strength | Largest storey drift in the Kocaeli runs of M1 0.8%, 0.31 of the 2.5% limit of NBC 105:2025 main code §5.5.3, p. 37 |
| Ties | Studs or ties on both faces and more horizontal bars, pp. 23 and 32 | Studs on both faces, horizontal bars 1.05% |

The walls had a plate of 4 or 5 mm and were 80 to 150 mm thick between their ends, so the numbers show the behaviour and are not used as strengths.

**Newer tests, read in full on 26 December 2026.**

| Paper | Finding | Here |
|---|---|---|
| Ji, Zhang, Cheng, Jia and Xu (2023), [doi:10.1061/JSENDH.STENG-11803](https://doi.org/10.1061/JSENDH.STENG-11803) (L319) | 21 walls carried 1.86 times the AISC strength of the plate alone in the mean and at least 1.31 times (Table 4). Plates were welded to steel sections along both edges | The same rule with 0.90 |
| Wang, Tao, Fan and Nie (2018), [doi:10.1061/(ASCE)ST.1943-541X.0002073](https://doi.org/10.1061/(ASCE)ST.1943-541X.0002073) (L320) | Piers in uplift keep their strength up to 0.55 of the steel yield force (p. 14). Walls failed early where the steel was poorly anchored at the base (pp. 9 and 10) | At most 0.37. The anchorage is not designed |
| Cho, Tupper, Cook and Mitchell (2004), [doi:10.1061/(ASCE)0733-9445(2004)130:5(762)](https://doi.org/10.1061/(ASCE)0733-9445(2004)130:5(762)) (L321) | Channels with welded studs at the wall ends did the work of bars and hoops | An option for the edge steel |

**State in this project.** The model has the plate and no edge steel. The strength above therefore holds only when the drawings add edge steel. An angle or a channel on each side of the plate, inside the 600 mm wall, keeps the outer sizes. Its size is not final. The joint study of Codex works with angles, and one size for both studies follows from there. The weld must carry 0.6 Fy t = 5.8 kN/mm, which is a full-penetration weld or a 19 mm fillet on both sides with E70 electrodes. The [plate key study](../nbc105/p28_collector_trial.py.md) found the same from its own model. Its keys work with four held edges and fail with free edges, and a 32 mm receiving section reaches 0.97.

Edge steel also raises the bending strength, so a wall can attract more shear before it yields. A run with edge steel has to show how much.

## Elastic model

| Part | Value | Reason |
|---|---|---|
| Element | `ShellMITC4` with `ElasticMembranePlateSection` on the nodes of the wall panel | Same element as the wall |
| Stiffness | E 200 GPa, ν 0.3, full thickness | Steel does not crack. The concrete wall keeps the reduced stiffness of NBC 105:2025 §3.4, Table 3-1, pp. 18-19 |
| Weight | 7,850 kg/m³ less the concrete that the plate replaces | About 1.5 kN/m² for 28 mm |

### Concrete beside the plate

Since 26 December 2026, 22:50, the concrete of a wall with a plate is only the concrete beside it: 600 − 36 = 564 mm. Before, the full 600 mm counted together with the plate, so 36 mm counted twice in stiffness and strength. The weight was already right.

| Place | Rule | Function |
|---|---|---|
| Elastic wall | One shell with the same E t and E t³ as the two leaves: t = √((600³ − 36³) / 564) = 618.8 mm, E × 564 / 618.8. The cracked factor of NBC 105:2025 main code §3.4 Table 3-1, p. 19, stays on top | `net_concrete` |
| Nonlinear wall | The strips of `E_SFI_MVLEM_3D` are 564 mm thick. `-ThickMod` keeps the out-of-plane stiffness of the two leaves. The bars keep their area, so their ratio grows by 600 / 564 | `nonlinear_concrete`, `concrete_only` |
| Design of the piers | Bending, axial force, NBC 105:2025 Annex A §5.2 shear stress (pp. 76-77) and construction joint on 564 mm. Least bar ratios and hoops stay on 600 mm | `concrete_only` |
| ACI rule for the nonlinear runs | The limit of the concrete alone counts 564 / 600. The plate alone still decides | [aci_wall_shear](aci_wall_shear.py.md) |
| Both Studio files | Wall shells of 564 mm beside plate shells of 36 mm. The out-of-plane stiffness there is a little low | [opensees_studio_project](../ui/opensees_studio_project.py.md) |

Effect on M1 at ULS: periods 2.220 → 2.232 s in Y, 1.823 → 1.831 s in X, so 0.5% longer. Codex found the double count and used the same two conditions in [CHS457](../../../validation/CHS457_RECHECK.md). `chs457_net` and `chs406_*` change old saved models. Do not apply them to a model built with this code, or the space of the plate is taken out twice.

Saved load cases, elastic modes and designs from before this change are refused. They carry no `wall_concrete` or `net_mm` entry.

`elastic_share` gives the force of the plate over the force of the concrete beside it, from the two stiffnesses. For 28 mm in a 600 mm wall at ULS it is 0.54 for shear and 0.62 for axial force and bending, for 36 mm 0.70 and 0.80. So the plate of 36 mm takes about 41% of the whole wall shear. `elastic_use` then checks the plate as a strip of steel:

- shear against 0.9 × 0.6 Fy × t × length, Eq. H6-1,
- axial force and bending against the plastic strength (N/Np)² + M/Mp ≤ 1, with the stress reduced for the shear by von Mises.

The second check is an engineering judgement on the safe side. AISC 341-22 asks only for the shear.

`require_no_plate` stops the [P25 study](../../../validation/P25.md) and the [quick comparison](../../../validation/R90_PLATE_REVIEW.md) on a model that already has the plate. They add their own plate to a model without one, so its weight and stiffness would count twice.

The wall forces used for the bars come from the concrete panels of the model. The part of the plate is left out there, because the plate has its own check. Concrete wall and plate together carry the whole force.

## Real yield strength

`elastic_use(..., expected=True)` compares axial force, bending and shear of the plate with 1.1 Fy and no safety factor, `EXPECTED_YIELD` from ANSI/AISC 341-22 Table A3.2, p. 9.1-6, for A572 Grade 50. Nonlinear reports use it. The linear checks keep 0.9 Fy. The model plate yields at 345 MPa and has no hardening, so it never reaches the reserve up to its tensile strength of 450 MPa.

## Limits

- The bond is perfect. Buckling of the plate is not modelled, because the concrete on both sides holds it.
- The plate also carries vertical force and bending. This is part of the result and raises the wall shear.
- The steel along the plate edges and around the doors is not designed and not in the model. ANSI/AISC 341-22 §H6 asks for it.
- Studs, splices and the crossing with the diagonal bars of the coupling beams need drawings and a check by the supervisor.
- Research model. Not a design approval.

## Storey-dependent embedded plates

Uniform models retain their saved wall_plate_mm. A taper must provide a plate_by_object_mm map and plate_schedule_mm with one entry per storey. The mesh audit checks elevations, concrete thickness, exact object coverage and coupling exclusions before gravity assembly. The load ledger replaces the displaced concrete. The steel and RC shells share nodes. This does not verify slip, stud capacity, edge transfer or buckling restraint.

[Worked checks](../../../validation/20261229_TAPER28/README.md)
