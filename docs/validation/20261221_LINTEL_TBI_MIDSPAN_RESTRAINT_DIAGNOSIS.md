# TBI lintel beam: spurious mid-span restraint from the mid_top rigid link (diagnosis, nothing changed)

Follow-up to finding 1 of launcher 44 ([edit record](../../engineering/agent_edits/2026-12-21/coupled-wall-check-launcher-44.json)). Research diagnostic only, not acceptance. No builder, runner, model value, support or mesh was changed. 32 physical supports; the 44 shear-wall mesh points stay shell nodes. No gravity was applied: this is an earthquake-only static load case.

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

## Proposed change (not applied; needs your decision)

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

## Literature basis for the modelling choice

- Naish, Fry, Klemencic & Wallace (2013), *Reinforced Concrete Coupling Beams—Part II: Modeling*, ACI Structural Journal 110(6), 1067–1076, [doi:10.14359/51686161](https://doi.org/10.14359/51686161) (L112; DOI checked on Crossref this session).
  - The paper's shear-hinge model and its Table 5 parameters are written in terms of chord rotation of a beam with a mid-span hinge.
  - This repository implements that basis as a guided (fixed-fixed) beam in `coupling_beam_hinge.beam_shear_stiffness`. That basis requires zero moment at mid-span, which the release restores.
  - The boundary conditions of the Part I test specimens (axial restraint, slab) were **not read**: see the [L112 digest](../../LITERATURE/PAPER_DIGESTS/L112_digest.md).
- Cheng, Tsai, Hung & Henry (2025), *Cyclic Responses of Axially Restrained Diagonally Reinforced Coupling Beams*, ACI Structural Journal 122(3), 105–117, [doi:10.14359/51744395](https://doi.org/10.14359/51744395) (title and authors checked on Crossref; only the abstract has been read in this repository).
  - Axial restraint changes coupling-beam cyclic response. So axial restraint should be modelled deliberately, with a calibrated stiffness, if wanted. It should not arise incidentally from a rigid diaphragm acting through an h/2 lever arm.
- PEER/ATC-72-1 (2010) and PEER TBI v2.03 (2017, L046) guidance on diaphragm restraint of coupling-beam elongation: **PENDING**. peer.berkeley.edu is blocked in this session, so neither text was read and nothing is quoted from them.
