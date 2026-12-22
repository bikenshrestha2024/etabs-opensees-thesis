# Component demands and load transfer of V156, source mesh and 1 m wall mesh

Date: 2026-12-22. Model label: UNKNOWN (not observed).
Models: `Saved_Project_V156` geometry with cracked walls (NBC 105:2025 Table 3-1, p. 19) on the source wall mesh, and the same
project rebuilt with a 1 m wall mesh. 32 physical supports. ULS, soil C, Z 0.35, I 1.0, R_μ 3.5, Ω_u 1.4. Tables written by
[component_transfer.py](../source/components/shared/component_transfer.py.md) during normal gravity, ESM and MRSM runs.

Solver results for design and for checking the load path. Not member design, ETABS equivalence or engineering acceptance.
NBC 105:2025 §3.2.1 does not permit ESM at ULS for this height; ESM is shown as the comparison case and MRSM or the nonlinear
analysis governs.

## 1. Findings that need an engineering decision

1. **The floors around the trusses pass a force as large as the base shear.** At floors 22 and 23 (outrigger and belt) and 24
   and 25 (cap truss) the rigid diaphragms move 13,000 to 24,000 kN between walls, columns and trusses. The base shear is
   24,940 kN. The rigid diaphragm makes this transfer possible without any slab stress. Check these floors with a semi-rigid
   slab, and design their collectors and shear friction for these forces.
2. **First-storey wall shear depends on how the wall base is held.** With the 32 point supports the walls carry 71 % of the
   first-storey shear on the source mesh, 59 % on the 1 m mesh and 55 % on a 0.5 m mesh. With the whole wall base line held the
   share settles at 75 %. Decide what stands under the walls (raft, pile cap or strip) before the first-storey walls and columns
   are designed. Section 4.
3. **Wall shear changes sign at the truss storeys** (about −19,000 kN at storey 23, ESM X+, against a storey shear of
   7,100 kN). Wall shear reinforcement there comes from this local demand, not from the storey shear.
4. **Damper stroke and velocity are small in elastic analysis:** about 11 mm and 38 mm/s at ULS for the steel diagonals. A
   damper replaces the diagonal and moves more; the final values must come from the nonlinear analysis.

## 2. Peak component demands

ESM X+ is signed; MRSM values are CQC envelopes with the §7.5 scale on forces (X 1.270, Y 1.750; 1 m mesh 1.320, 1.798).

| Quantity | ESM X+ source / 1 m | MRSM X source / 1 m | MRSM Y source / 1 m |
|---|---|---|---|
| Base shear used for scaling (kN) | 24,940 / 24,981 | 24,940 / 24,981 | 26,453 / 26,496 |
| Coupling beam: V at mid-span (kN) | 3,314 / 3,250 | 3,317 / 3,266 | 432 / 424 |
| Coupling beam: M at the face (kN·m) | 2,218 / 2,306 | 2,218 / 2,327 | 476 / 401 |
| Coupling beam: design rotation (mrad) | 1.70 / 1.87 | 1.59 / 1.68 | 0.09 / 0.12 |
| Outrigger diagonal: N (kN) | 2,174 / 2,290 | 1,791 / 1,875 | 1,967 / 2,070 |
| Outrigger diagonal: design elongation (mm) | 10.2 / 10.8 | 7.8 / 7.9 | 6.2 / 6.4 |
| Outrigger diagonal: design pseudo-velocity (mm/s) | 31.5 / 33.2 | 38.0 / 36.5 | 31.1 / 31.0 |
| Belt diagonal: N (kN) | 1,242 / 1,217 | 1,028 / 1,001 | 1,226 / 1,237 |
| Cap diagonal: N (kN) | 1,470 / 1,563 | 1,209 / 1,278 | 1,095 / 1,156 |
| Outer pier P1 at the base: N (kN) | 57,042 / 55,442 | 50,912 / 49,070 | 0 |
| Outer pier P1 at the base: M about X (kN·m) | 0 | 0 | 147,870 / 137,199 |
| Middle pier P2 at the base: V (kN) | 8,961 / 8,253 | 9,134 / 8,433 | 6,713 / 5,532 |
| Largest wall-end stress, without gravity (MPa) | 23.5 / 23.8 | 21.8 / 21.6 | 17.8 / 13.2 |

The largest coupling-beam shear is in storey 2, spandrel S1. The outer piers carry the wall couple as axial force (±57 MN in
X), so the coupling beams make most of the wall overturning resistance in X. In Y the lintels are not in the plane of the load
and the piers bend as separate walls.

![Storey forces by element family, ESM X+](20261222_COMPONENT_LOAD_TRANSFER_V156/ESM_X_storey_forces.png)

![Coupling beams over the height, ESM X+](20261222_COMPONENT_LOAD_TRANSFER_V156/ESM_X_coupling_beams.png)

![Braces, MRSM X](20261222_COMPONENT_LOAD_TRANSFER_V156/MRSM_X_braces.png)

## 3. Rigid diaphragm action

Force each floor passes to the vertical elements (kN; ESM X+ signed, 1 m mesh). The sum equals the seismic force applied at the
floor.

| Floor | Walls | Columns | Outrigger | Belt | Cap | Applied at the floor |
|---|---|---|---|---|---|---|
| 1 | −7,794 | 7,803 | — | — | — | 10 |
| 21 | 4,740 | −2,798 | — | — | — | 1,941 |
| 22 | 22,203 | 11,912 | −14,825 | −17,121 | — | 2,168 |
| 23 | −16,767 | −12,833 | 14,825 | 17,121 | — | 2,346 |
| 24 | 15,107 | 8,557 | — | — | −21,135 | 2,529 |
| 25 | −17,180 | −1,725 | — | — | 21,135 | 2,229 |

The source mesh gives the same picture: 24,164 kN to the walls at floor 22. MRSM envelopes at floor 22 are 18,000 to
19,900 kN in X and 21,900 to 22,600 kN in Y.

A truss between two floors pushes one floor and pulls the other. The walls and columns between them take the opposite pair, so
the walls see a reversed shear in that storey. Transfer slabs of this kind are known from basements and from belt trusses that
work through the floors: Nair, R. S. (1998), "Belt Trusses and Basements as Virtual Outriggers for Tall Buildings",
*Engineering Journal* 35(4), 140–146, [doi:10.62913/engj.v35i4.710](https://doi.org/10.62913/engj.v35i4.710) (bibliographic
record checked on Crossref; paper not read for this report).

NBC 105:2025 §2.2.4 D (p. 14) asks for the diaphragm to be rigid enough and §1.3 (definitions 22 and 29, p. 3) separates rigid
from flexible diaphragms. The transfer force itself must be resisted by the slab, its collectors and the wall–slab joint.

![Diaphragm transfer, ESM X+](20261222_COMPONENT_LOAD_TRANSFER_V156/ESM_X_diaphragm_transfer.png)

## 4. How the wall base is held

Elastic model, cracked walls, lateral probe of 0.1 g × seismic mass in X.

| Wall mesh | Base condition | Wall share of storey shear, storey 1 / 2 / 3 / 12 | Roof X (mm) | Peak lintel V (kN) |
|---|---|---|---|---|
| Source | 32 supports (contract) | 0.709 / 0.892 / 0.868 / 0.735 | 138.1 | 3,599 |
| 1 m | 32 supports (contract) | 0.587 / 0.880 / 0.844 / 0.714 | 152.7 | 3,536 |
| 0.5 m | 32 supports (contract) | 0.548 / 0.874 / 0.836 / 0.707 | 157.4 | 3,546 |
| Source | 32 + 44 wall mesh points (diagnostic) | 0.797 / 0.902 / 0.892 / 0.744 | 130.6 | 3,656 |
| 1 m | 32 + every wall node on the base line (diagnostic) | 0.755 / 0.904 / 0.875 / 0.732 | 138.6 | 3,595 |
| 0.5 m | 32 + every wall node on the base line (diagnostic) | 0.748 / 0.899 / 0.871 / 0.729 | 141.3 | 3,614 |

**Reading.** A wall held at separate points sinks and slides between them, and a finer mesh lets it move more: the first-storey
share keeps falling with refinement. A wall held along its base line settles (0.755 to 0.748). From storey 2 up the two conditions
differ by 1 to 4 %, and the peak lintel shear by about 2 %.

The model keeps the 32 physical supports of the project contract; the 44 wall mesh points are not turned into supports here.
The diagnostic rows only show what the assumption is worth. Two safe steps until the foundation is confirmed: design the
first-storey walls for the larger wall share (line-held) and the first-storey columns for the larger column share (32 supports).

This also explains most of the longer period of the 1 m mesh reported on
[2026-12-21](20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md): with 32 supports the roof moves 10.5 % more on the 1 m mesh,
with the base line held 6 %.

## 5. Gravity load path, 1.0D + 1.0L

100 % dead and 100 % live load, SLS stiffness; not the seismic weight (NBC 105:2025 Table 5-1, p. 30). Each load source is
followed to the ground with the tangent of the solved state (kN, source / 1 m mesh).

| Load source | Applied | Floor → beams | Floor → columns | Floor → walls | Floor → lintels | Base in columns | Base in walls |
|---|---|---|---|---|---|---|---|
| Slab self-weight | 44,987 | 19,219 / 22,115 | 12,094 / 9,559 | 10,329 / 10,543 | 3,344 / 2,770 | 29,094 / 29,589 | 15,893 / 15,398 |
| Floor finish | 18,000 | 7,690 / 8,849 | 4,839 / 3,825 | 4,133 / 4,218 | 1,338 / 1,108 | 11,641 / 11,839 | 6,359 / 6,161 |
| Partition | 18,000 | 7,690 / 8,849 | 4,839 / 3,825 | 4,133 / 4,218 | 1,338 / 1,108 | 11,641 / 11,839 | 6,359 / 6,161 |
| Live | 48,000 | 20,507 / 23,596 | 12,905 / 10,199 | 11,021 / 11,249 | 3,568 / 2,956 | 31,043 / 31,571 | 16,957 / 16,429 |
| All loads | 320,048 | 33,200 / 45,727 | 53,111 / 42,232 | 27,617 / 30,074 | 15,059 / 10,954 | 211,906 / 214,752 | 106,849 / 104,133 |

- No slab load goes to the braces directly; the braces receive their load through the joints of the trusses.
- Beams pass 79,802 / 94,470 kN to columns and 13,936 / 13,369 kN to walls. The mesh moves load between the beam and column
  joints because slab and beams share only the mesh nodes; the total per floor and the base split change by less than 3 %.
- The base values add to 318,755 kN (source mesh). The other 1,292 kN are applied directly on supports.

![Floor load path, 1.0D+1.0L](20261222_COMPONENT_LOAD_TRANSFER_V156/Gravity_floor_load_path.png)

## 6. Balance checks

| Check | Gravity | ESM X+ | MRSM, largest single mode |
|---|---|---|---|
| Net force at every free joint (kN) | 2.1e-10 | 5.5e-9 | not defined for an envelope |
| Storey cut minus the load above (kN) | 3.8e-8 of 318,718 | ≤ 1e-7 | X 231 / 249 of 18,107 / 17,440; Y 318 / 338 of 13,106 / 12,723 |
| Floor transfer minus the load at the floor (kN) | 1.3e-10 | 1.8e-9 | X 70 / 75; Y 88 / 93 |
| Elements left out | 0 | 0 | 0 |

The MRSM remainder is the P-Delta storey shear: modal member forces are recovered from the modal displacement alone. It is
1.3 to 2.7 % of the modal cut.

With beam-hinge lintels (`OPENSEES_LINTEL_BEAM_HINGE=TBI`) the coupling-beam table equals
[launcher 44](../programs/COUPLED_WALL_CHECK.md) exactly: difference in V 0 kN, rotation 1.4e-17 rad, on both meshes.

A balance check shows that no force is lost in the tables. It does not show that the model represents the building.

## 7. Reproduce

```sh
python tools/rebuild_saved_project.py Saved_Project_V156 ../Saved_Project_V156_1M_CRACKED
```

Open the rebuilt project in the converter and run gravity, ESM and MRSM; every run writes the tables. The scripts used here are
in `engineering/agent_edits/2026-12-22/component_transfer_scripts/`.
