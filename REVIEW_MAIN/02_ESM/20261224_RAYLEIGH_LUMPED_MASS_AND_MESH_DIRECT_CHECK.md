# Rayleigh period, lumped floor mass and mesh: direct OpenSeesPy check

Date: 24 December 2026. Layouts M0 to M6, common sizes, M45, 32 supports. Research output, not a design approval.

The check ran as plain OpenSeesPy commands. Its formulas were typed from the printed pages of NBC 105:2025 and use no project code. Scripts and all periods: [rayleigh_direct_scripts](../../engineering/agent_edits/2026-12-24/rayleigh_direct_scripts/), table `Period_Results.csv`.

## Basis

| Item | Value | Source |
|---|---|---|
| Supports | 32 foundation points | Project basis |
| X walls | Two connected 12 m walls, Y = 6 and 12 m, X = 6 to 18 m, doors at 8–10 and 14–16 m, Lwi = 12 m | Author decision, 12 November 2026 |
| Aw | X 2.5915 m², Y 2.9374 m², measured again on the solved mesh | NBC 105:2025 §5.1.2, printed pp. 29–30 |
| Live load in the seismic weight | 0.30 on every floor. The top floor carries floor live load | Table 5-1, printed p. 30; author decision, 24 December 2026 |
| Wall, column and beam stiffness | 0.50 / 0.70 / 0.35 at ULS, 0.70 / 0.90 / 0.70 at SLS | Table 3-1, printed p. 19 |
| Slab stiffness | 0.25 at ULS, 0.35 at SLS. The slab is beam-supported, and Table 3-1 lists flat slabs only | IS 16700:2023 Table 5; author decision, 24 December 2026 |

## Period

T1 = 2π √(Σ Wi di² / (g Σ Fi di)), §5.1.1 Eq. 5.1(1), printed p. 28. The shorter of this and 1.25 × the empirical period is used (§5.1 and §5.1.3, printed pp. 28 and 30). The limit is 1.7721 s in X and 1.6645 s in Y.

| Layout | ULS X, s | ULS Y, s | SLS X, s | SLS Y, s | Used at ULS X / Y, s | V at ULS X / Y, kN |
|---|---|---|---|---|---|---|
| M0 | 1.9653 | 2.5507 | 1.5670 | 2.0911 | 1.7721 / 1.6645 | 29,098 / 30,980 |
| M1 | 1.8065 | 2.3183 | 1.4932 | 1.9876 | 1.7721 / 1.6645 | 29,132 / 31,015 |
| M2 | 1.9660 | 2.5516 | 1.5676 | 2.0918 | 1.7721 / 1.6645 | 29,132 / 31,015 |
| M3 | 1.7593 | 2.2795 | 1.4639 | 1.9662 | 1.7593 / 1.6645 | 29,405 / 31,080 |
| M4 | 1.8558 | 2.4367 | 1.5144 | 2.0441 | 1.7721 / 1.6645 | 29,192 / 31,080 |
| M5 | 1.7294 | 2.2535 | 1.4519 | 1.9594 | 1.7294 / 1.6645 | 30,009 / 31,179 |
| M6 | 1.8404 | 2.4279 | 1.5108 | 2.0464 | 1.7721 / 1.6645 | 29,286 / 31,179 |

- All 28 periods agree with the design run within 0.02 %.
- The natural period of the same model, with its masses at their own nodes, is within 0.2 % of the Rayleigh value in every case.
- The clause ignores torsion. The floors do not twist under these forces, so holding the twist changes nothing.

## Lumped floor mass

§5.2, printed p. 30, takes the dead load and the factored live load between the mid-heights of the adjacent storeys. The floor weights use the weight at each mesh point. An exact cut of every wall, column and beam at the mid-heights gives 0.17 % less total weight. The difference sits at floor 1 and the roof. It makes the Rayleigh period 0.1 % shorter and changes the base shear by 0.2 % or less. The present weights are on the safe side, so they stay.

## Mesh

Every panel was cut 2×2, and 3×3 for M6 at ULS.

| M6 at ULS | Present mesh | 2×2 | 3×3 |
|---|---|---|---|
| Nodes | 11,272 | 45,148 | 100,124 |
| Rayleigh X / Y, s | 1.840 / 2.428 | 1.937 / 2.506 | 1.971 / 2.543 |
| Period used X / Y, s | 1.772 / 1.665 | 1.772 / 1.665 | 1.772 / 1.665 |
| Base shear X / Y, kN | 29,286 / 31,179 | 29,286 / 31,179 | 29,286 / 31,179 |
| Roof movement X / Y | reference | +10 % / +6 % | +13 % / +9 % |
| Base shear in the ground-storey columns X / Y | 28 % / 26 % | 38 % / 34 % | 43 % / 38 % |

- **Period and base shear.** M0, M3, M5 and M6 were cut 2×2. The period grows by about 5 % in X and 3 % in Y. The base shear never rises. It falls by up to 2.4 % at ULS (M5) and 5 % at SLS in X.
- **Drift.** Storey drift grows by up to 10 % in X and 7 % in Y under the same forces. Applied to the design run, the highest ULS drift is about 1.7 % against 2.5 %, and the highest SLS drift about 0.27 % against 0.6 % (§5.5.3, printed p. 37).
- **Member forces.** Under the earthquake forces alone, the largest ground-storey column moment grows by 22 to 30 % on the 2×2 mesh, the largest beam moment by 8 to 12 % and the largest beam shear by 36 to 53 %. The beam shear is read on a segment half as long, so part of that rise is local.

This matches the [study of 21 December 2026](../../docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md), which found 3–5 % longer periods and about 7 % more drift on a 1 m wall mesh, and advised that mesh for drift and member actions.

**Open.** The seven layouts pass every load combination on the present mesh. Their member checks have not been repeated on a finer mesh, and the ground-storey columns are the most sensitive members.

## A limit of OpenSees found on the way

`ASDEmbeddedNodeElement` with three retained nodes loses the vertical coordinate of the tied point (`TRI_3D_U` in [ASDEmbeddedNodeElement.cpp](https://github.com/OpenSees/OpenSees/blob/master/SRC/element/CEqElement/ASDEmbeddedNodeElement.cpp)). On an upright wall it gives wrong weights and locks the wall. The project model uses the three-node form on flat slabs only and the four-node form on walls, so it is not affected. New wall ties must use four retained nodes.
