# Steel plates inside the concrete walls

[Source](../../../../components/nonlinear_time_history/wall_steel_plates.py) · [Shear rule](aci_wall_shear.py.md) · [Run checks](wall_coupling_checks.py.md) · [Designed bars](designed_reinforcement.py.md) · [Tests](../../tests/test_wall_steel_plates.py.md)

In the nonlinear runs the walls carry more shear than ACI 318-25 Appendix A allows for reinforced concrete. More horizontal bars do not help, because the concrete limit governs. A steel plate in the middle of the wall adds shear strength without a thicker wall and without a higher concrete grade. It is the same idea as the ribs on the steel braces, with the same steel, fy 345 MPa.

## How to use it

Give a wall row of the reinforcement design the key `plate_mm`. A row without it has no plate. The run then

1. adds one plate element to every wall panel of that pier, also beside the coupling beams,
2. counts the plate in the pier shear, the storey shear and the energy of the run,
3. saves the plate part of the shear, and the peaks of its forces and strains,
4. checks the shear against the plate.

## The rule

| Step | Rule | Place |
|---|---|---|
| Strength | Vn = 0.6 Asp Fy, φ 0.90. The concrete is not counted | ANSI/AISC 341-10 Eq. H6-1, printed p. 9.1-100 |
| Demand | 1.3 times the mean of the records | ASCE/SEI 7-22 Eq. 16.4-1, p. 190 |
| Least plate | 9.5 mm. Here 10 mm | ANSI/AISC 341-10 §H6.4a, printed p. 9.1-100 |
| Concrete cover of the plate | 100 mm each side, bars at least 0.25% both ways, studs or ties | ANSI/AISC 341-10 §H6.5c, printed p. 9.1-101 |

The mean stress over the wall may reach 0.9 × 0.6 × 345 × t / (600 × 1.3). That is 7.2 MPa for 30 mm and 4.8 MPa for 20 mm. A wall passes with the plate alone or with the reinforced concrete alone. The two strengths are never added.

The 2022 edition of AISC 341 was not available. Check it before a final design. EN 1998-1:2004 §7.11, printed pp. 186-187, has rules for the same kind of wall.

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

## Limits

- The bond is perfect. Buckling of the plate is not modelled, because the concrete on both sides holds it.
- The plate also carries vertical force and bending. This is part of the result and raises the wall shear.
- Studs, splices and the crossing with the diagonal bars of the coupling beams need drawings and a check by the supervisor.
- Research model. Not a design approval.
