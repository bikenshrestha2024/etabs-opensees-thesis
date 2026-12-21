# TBI lintel beam: spurious mid-span restraint from the mid_top rigid link (diagnosis; fix applied 2026-12-21)

Follow-up to finding 1 of launcher 44 ([edit record](../../engineering/agent_edits/2026-12-21/coupled-wall-check-launcher-44.json)). Research diagnostic, not acceptance. The diagnosis changed nothing. The fix was applied afterwards at the user's request; see **Applied fix** below. No runner, model value, support or mesh was changed. 32 physical supports; the 44 shear-wall mesh points stay shell nodes. No gravity was applied: this is an earthquake-only static load case.

## Set-up

- Source: `Saved_Project_V156/OpenSees_Complete_Model_Data_V118.json`, SHA-256 `e2afded883d157f522520990cfd9530660b886bac86a84c54ddb93f68d08aebb` (tracked folder read only). A scratch copy was re-assembled with `prepare_complete_export`, giving SHA-256 `87b1d859cda13429d71fe1716ef20779f59d65e56ae2c7316ad5971209b3460c`.
- Model: `OPENSEES_LINTEL_BEAM_HINGE=TBI`, `build_complete_model(mode="elastic", preload=False, limit_state="ULS")`. There is no `regular_grid_m`, so every lintel is the 2×1 topology: ln = 2.0 m, h = 1.5 m, tw = 0.6 m, k = 700,470 kN/m (`beam_shear_stiffness`, TBI).
- Load: NBC 105:2025 ESM X at the floor masters, using launcher 44's spectrum (ULS, soil C, Z 0.35, I 1.0, R_mu 3.5, Ω_u 1.4, T1_X 2.0386 s). V_base = 24,940 kN.
- Read: spring force, beam-half `localForce` (in-plane My, Vz, N), and the forces in every rigid link of the lintel. Rotation is computed as in `coupled_wall.measure`.
- Script: [lintel-midspan-restraint-diag.py](../../engineering/agent_edits/2026-12-21/lintel-midspan-restraint-diag.py). Each variant edits only the scratch OpenSees domain; the builder is not changed.

## Measured, storey 14, bay W21 (W22, W37 and W42 agree to within 0.1 %; storeys 1 and 25 show the same pattern)

| Quantity | As built | Guided beam (V ln/2 at the ends, 0 at mid-span) |
|---|---:|---:|
| Spring shear V | 1,836.3 kN | — |
| Left / right half shear Vz | 1,862.5 / 1,836.3 kN | equal |
| End moments, left / right | 973.2 / 968.8 kN·m | 1,836 kN·m |
| Mid-span moments, left half j / right half i | 889.3 / 867.5 kN·m | 0 |
| Half axial force N, left / right | −1,767.5 / +1,494.0 kN | equal |
| (V/(k·ln)) / measured rotation | 2.62 | 1.00 |

Each half bends in double curvature, with its inflection near its own quarter point. In effect the beam behaves as two short fixed-fixed beams.

**Force in the m1 → mid_top link (on the beam side, at m1):**

- Horizontal force along the beam axis: 3,261.5 kN. This equals N_left − N_right.
- Moment at m1: 1,756.7 kN·m. This equals the mid-span moment jump, 889.3 + 867.5.
- Moment at mid_top: 689.4 kN·m, taken by slab plate bending.
- Vertical force: 26.2 kN. This is the left/right half-shear difference (1.4 %).
- Check: 3,261.5 kN × h/2 (0.75 m) = 2,446 kN·m = 1,756.7 + 689.4.

The m2 → mid_bottom link carries zero. mid_bottom is a dangling shear-wall node.

mid_top is a slave of the rigid floor diaphragm (it belongs to FLOOR and SHEAR WALL shells). left_top and right_top are slaves of the same diaphragm.

## Which connection carries the restraint

Each variant changes only the m1 → mid_top connection, for all 100 lintels. The rigid link stays, and a zeroLength element joins its upper node to mid_top.

| Variant at mid_top | V (storey 14) | Mid-span moment | Ratio | Ratio at storeys 1 / 25 |
|---|---:|---:|---:|---:|
| As built (rigid, 6 DOF) | 1,836 kN | 889 kN·m | 2.62 | 2.62 / 2.62 |
| Translations tied, rotations free (pin) | 2,489 kN | 1,199 kN·m | 2.60 | — |
| Vertical + out-of-plane tied, along-axis translation and rotations free | 2,342 kN | 8 kN·m | 0.98 | 0.98–0.99 / 0.98–0.99 |
| Vertical only | 2,342 kN | 8 kN·m | 0.98 | 0.98–0.99 / 0.98–0.99 |
| Link removed | 2,358 kN | 0.4 kN·m | 0.99 | 0.99 / 0.99 |

With the along-axis translation released, end moments are 2,366 / 2,351 kN·m against V ln/2 = 2,342 (about 1 %) and the half axial forces are equal (14.9 kN). The slab still carries 32 kN vertically (1.4 %).

**Cause.** The restraint is the along-axis translation of the rigid floor diaphragm, transmitted through the rigid vertical link with a lever arm of h/2. Slab bending is not the main source: releasing the rotations alone leaves the ratio at 2.60. The diaphragm holds mid_top level with the jamb tops. The beam is axially stiff. The link therefore forces the mid-span section rotation to follow the wall rotation, which removes the mid-span inflection point that a guided beam needs.

Consequences in the as-built model:

- Spring shear is 0.78 of the guided value.
- About 3.3 MN per lintel per storey travels axially through the beam into the diaphragm, which changes the pier axial forces and the degree of coupling.
- In the nonlinear stage, the link keeps carrying moment after the spring reaches Vn. The mechanism then no longer matches the chord-rotation basis of Naish Table 5.

## Proposed change (as first proposed)

In `build_lintel_beam_hinges`, replace the 6-DOF rigid link m1 → mid_top with:

1. a rigid link from m1 to a new node c at mid_top's coordinates, and
2. a `zeroLength` element c–mid_top that ties only the vertical translation and the out-of-plane horizontal translation, with stiffness `HINGE_RIGID_STIFFNESS`.

The along-axis translation and all three rotations are released.

This keeps the slab connection for vertical load and out-of-plane support, and keeps the floor in contact with the beam. It removes the spurious mid-span moment. The release variant above reproduces the guided relation within 2 % on the assembled building.

Untested items with the same mechanism:

- The regular-grid interior-station top links (`stations[1]`, `stations[3]`).
- The `ASDEmbeddedNodeElement` top-edge stations, which also tie along-axis translation at z_top with an h/2 lever.

V156 has neither, so they need a grid-model test before the same release is applied there.

Acceptance test for the change:

- isolated beam ratio 1.00 unchanged;
- assembled ratio within 2 %;
- mid-span moment below 1 % of V ln/2;
- equal half axial forces;
- spring sign equal to the shell cut sign.

After that, rerun launcher 44 and every lintel NLTHA result built with the TBI or NAISH option. Those results are affected and stay PROVISIONAL.

Alternative: removing the link gives the same beam behaviour but loses the slab's vertical support at mid-span. It is not recommended.

## Applied fix (2026-12-21, user approved)

The builder applies an equivalent and leaner form of the release. It does not add a node and a zeroLength element. Instead, the same m1 → mid_top `elasticBeamColumn` gets its in-plane moment released at both ends (`-releasey 3`, local y of the vertical-link transformation). A member pinned at both ends in the wall plane carries no along-axis shear, but still carries vertical and out-of-plane force.

Why this form:

- Element count, tags, element types and node count stay unchanged. `damping_regions`, `tools/kobe_recovery/coupling_scan.py` and `m6_opening_trial.py` rely on that topology.
- The release is applied only when mid_top is already held in the open domain: used by an element built earlier, or MP-constrained (floor shells and diaphragm slaves are built before the lintels in `assembly.py`). Isolated fixtures keep the old link, because there a pinned link would leave mid_top unrestrained.

On the assembled V156 building, the fixed builder (no monkeypatching) gives:

| | Storey 1 | Storey 14 | Storey 25 |
|---|---:|---:|---:|
| Ratio V/(k·ln) ÷ measured rotation | 0.982–0.989 | 0.984–0.987 | 0.984–0.987 |
| Mid-span moment | 10–20 kN·m | 4–8 kN·m | 3–4 kN·m |
| Link along-axis force and in-plane moment | 0 | 0 | 0 |
| Slab vertical force in the link | 7–33 kN | 21–31 kN | 12–19 kN |

At storey 14, V = 2,342 kN with end moments 2,365 / 2,350 kN·m, against V ln/2 = 2,342 kN·m.

Regression test: `tests/test_lintel_beam_hinge_20261213.py::test_floor_tie_leaves_guided_beam_with_zero_midspan_moment`. It builds one lintel with a rigid diaphragm holding mid_top in plan and checks:

- end moment = P ln/2 within 0.1 %;
- mid-span moment and along-axis floor force below 0.1 %.

On the old builder it gives 501 instead of 1,000 kN·m.

Launcher 44 TBI results and any TBI or NAISH lintel NLTHA results from before this commit are superseded and must be rerun. The rerun of launcher 44 is recorded in the edit record.

## Follow-up: grid-header links and top-edge stations (checked 2026-12-21; option (a) applied, (b) open)

**Grid headers cannot be built from V156.** Its X source joints lie on a 0.4 m pitch (6.0, 6.4, …, 8.0). A compatible `regular_grid_m` therefore gives 5 or 10 header columns across the 2 m opening. `lintel_beam_hinge_plan` accepts only 2 (a 1 m grid) or 4. Both scratch attempts stopped at assembly with "Off-grid source joint … requires a compatible regular grid".

The grid path was instead checked on a synthetic guided storey ([script](../../engineering/agent_edits/2026-12-21/lintel-grid-header-restraint-diag.py)). Set-up:

- E 30 GPa, ln 2.0 m, h 1.5 m, tw 0.6 m.
- A rigid diaphragm on a fixed master holds every top-row node, and slab bending holds the in-plane rotation of the interior top nodes.
- The left jamb is fixed; the right jamb is guided; P = 1,000 kN at the right jamb.

| Header | Builder | Spring V | End moment (guided 1,000 kN·m) | P/(k·δ) |
|---|---|---:|---:|---:|
| 2×2 (1 m grid; centre station = mid_top) | current (with the fix) | 1,000 | 1,000 | 0.994 |
| 4×2 (interior stations at ln/4 and 3ln/4) | current (with the fix) | 1,000 | 252 | **3.82** |
| 4×2 | interior-station top links also released (`-releasey 3`, test only) | 1,000 | 1,000 | 0.994 |

The 4×2 interior-station links to the held top row restrain the beam by the same mechanism. The same release fixes them. The synthetic floor is an upper bound: fully rigid, with full rotational restraint.

**Top-edge stations** (`lintel_top_edge_fractions`, `ASDEmbeddedNodeElement`) were checked on the real V156 TBI model, ESM X, fractions [0.25, 0.75] ([script](../../engineering/agent_edits/2026-12-21/lintel-top-edge-restraint-diag.py)):

| Storey 14, W21 | V spring | Ratio | Each top-edge link at the beam end: Fx / Fz / My |
|---|---:|---:|---|
| No top-edge stations (reference, fixed builder) | 2,342 kN | 0.984 | — |
| Top-edge stations as built | 1,896 kN | **2.47** | ≈ 2.13 MN / ≈ 1.1–1.24 MN / ≈ 1.6 MN·m |
| Top-edge links' in-plane moment released at the beam end (test only) | 913 kN | **0.47** | 0 / ≈ 2.9 MN / 0 |

Storeys 1 and 25 give 0.47–0.51 with the release.

The top-edge stations have **two** problems:

1. The moment-rigid link reproduces the along-axis restraint (ratio 2.47).
2. The embedding ties each upper node *vertically* to the straight floor-shell edge between the jamb top and mid_top. That is a kinematic constraint from the slab element's linear shape function, not a physical slab stiffness. Once the moment is released, most of the beam shear bypasses the mid-span spring through the slab edge: the spring carries about 39 % of the beam shear at storey 14.

The moment release alone is therefore **not** a fix for the top-edge option. Releasing the vertical tie as well would leave only out-of-plane coupling, which defeats the option's purpose (slab load transfer at the top edge).

**Options for the user (none applied):**

- (a) Extend the current rule to interior-station top links whose top node is held. Small; tested above on the synthetic storey.
- (b) For top-edge stations, refuse the combination with the beam-hinge model, or keep only the out-of-plane tie, until a slab-to-lintel transfer that does not bypass the hinge is defined and tested.

The top-edge option is opt-in (default off) and is used by `tools/kobe_recovery/m6_opening_trial.py`. Its earlier results carry this restraint.

**Option (a) applied (user approved).** The release rule now covers every link from a beam-axis station other than the two jamb ends to a floor-held node above the axis.

- Builder 4×2 header on the synthetic storey: 0.994, end moment 1,000 kN·m, 3 links released. Before: 3.82 and 252 kN·m.
- 2×2 header and V156 (2×1) are unchanged: 0.994 and 0.984.
- Top-edge links are unchanged (V156 ratio 2.47), because their upper nodes are created by the builder and are not held beforehand.
- Regression test: `tests/test_lintel_top_edge_transfer.py::test_regular_header_held_by_floor_stays_a_guided_beam` (2×2 and 4×2). The 4×2 case fails on the previous builder.
- Option (b), the top-edge stations, remains open.

## Literature basis for the modelling choice

- Naish, Fry, Klemencic & Wallace (2013), *Reinforced Concrete Coupling Beams—Part II: Modeling*, ACI Structural Journal 110(6), 1067–1076, [doi:10.14359/51686161](https://doi.org/10.14359/51686161) (L112; DOI checked on Crossref this session).
  - The paper's shear-hinge model and its Table 5 parameters are written in terms of chord rotation of a beam with a mid-span hinge.
  - This repository implements that basis as a guided (fixed-fixed) beam in `coupling_beam_hinge.beam_shear_stiffness`. That basis requires zero moment at mid-span, which the release restores.
  - The boundary conditions of the Part I test specimens (axial restraint, slab) were **not read**: see the [L112 digest](../../LITERATURE/PAPER_DIGESTS/L112_digest.md).
- Cheng, Tsai, Hung & Henry (2025), *Cyclic Responses of Axially Restrained Diagonally Reinforced Coupling Beams*, ACI Structural Journal 122(3), 105–117, [doi:10.14359/51744395](https://doi.org/10.14359/51744395) (title and authors checked on Crossref; only the abstract has been read in this repository).
  - Axial restraint changes coupling-beam cyclic response. So axial restraint should be modelled deliberately, with a calibrated stiffness, if wanted. It should not arise incidentally from a rigid diaphragm acting through an h/2 lever arm.
- PEER/ATC-72-1 (2010) and PEER TBI v2.03 (2017, L046) guidance on diaphragm restraint of coupling-beam elongation: **PENDING**. peer.berkeley.edu is blocked in this session, so neither text was read and nothing is quoted from them.
