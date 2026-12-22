# Sensitivity of the four follow-up options from the phased FE check (V156)

Date: 2026-12-21. Follows [20261221_OPENING_WALL_BUILDING_FE_CHECK.md](20261221_OPENING_WALL_BUILDING_FE_CHECK.md).
Status: DIAGNOSTIC, NOT ENGINEERING ACCEPTANCE. Native Windows re-run: PENDING.

Common to every run:
- assembled scratch copies of `Saved_Project_V156`, elastic and unloaded, ULS, PHYSICAL_32 supports;
- the same NBC 105:2025 ESM storey forces in every variant (soil C, Z 0.35, I 1, Rμ 3.5, Ωu 1.4, Ωs 1.2,
  T1 2.0386 / 1.702 s);
- K assembled element by element and checked against the OpenSees displacements, as in the phased check.

Scripts in `engineering/agent_edits/2026-12-21/`:
- `opening-wall-building-fe-check.py`, with the `LINTEL_LINK_FACTOR` and `FE_CHECK_FOLDER` options;
- `lintel-option-sensitivity.py`;
- `spandrel-shell-mesh-convergence.py`.

## (c) TBI rigid-link stiffness: applied

Before this change, every lintel rigid link had A = 10 m² and J = Iy = Iz = 10 m⁴. On the 0.6 × 1.5 m V156 lintel,
that is 11× its area, 59× its in-plane inertia and 370× its out-of-plane inertia. The links are now sized from the
lintel's own gross section, through `lintel_beam_hinge.rigid_link_section`:

> link A, Iy, Iz, J = `RIGID_LINK_SECTION_FACTOR` × the lintel's A, tw·h³/12, h·tw³/12, and their sum.

Sweep over the factor. "Accuracy" is V/(k·ln·θ) over all 100 lintels under ESM X; 1.0 would mean the lintel rotation
equals the guided-beam formula.

| Factor | κ₂ of scaled K | Accuracy: median (min–max) |
|---|---|---|
| 1 | 5.7e6 | 0.943 (0.879–0.996) |
| 3 | 9.4e6 | 0.972 (0.944–0.997) |
| **10 (adopted)** | **2.2e7** | **0.983 (0.973–0.991)** |
| 30 | 5.9e7 | 0.986 (0.983–0.989) |
| 100 | 1.9e8 | 0.987 (0.986–0.989) |
| 300 | 5.6e8 | 0.987 (0.986–0.989) |
| 1000 | 1.9e9 | 0.988 (0.986–0.989) |
| previous fixed arms | 2.0e8 | 0.986 (0.978–0.993) |

The condition number grows almost linearly with the factor, while accuracy saturates by about 30. Factor 10:
- cuts κ₂ 9× (2.0e8 → 2.2e7) and the ESM solve error 7× (1.8e-9 → 2.4e-10);
- leaves the lintels 0.5 % (median) softer than the stiff limit.

Building response, previous arms → factor 10:

| | Previous arms | Factor 10 |
|---|---|---|
| T1 | 2.396 s | 2.397 s |
| T2 | 1.953 s | 1.954 s |
| Roof drift X | 166.1 mm | 166.3 mm |
| Σ lintel shear, ESM X | 211,423 kN | 211,338 kN (−0.04 %) |

Not adopted: factor 3 and below lose 1.6–4.5 % of lintel stiffness, and only factor 1 approaches the SHELL model's
conditioning (2.6e6).

MP `rigidLink` constraints were also considered and are not feasible here. The lintel top nodes are rigid-diaphragm
slaves, and the Transformation handler cannot chain constraints. The beam-end node would also need ties to two jamb
nodes at once. `coupling_beam_probe.py` uses elastic arms in the building for the same reason. It still uses the fixed
`RIGID_AREA_M2` / `RIGID_INERTIA_M4` and is unchanged.

## (a) and (b) Spandrel model: shell mesh versus TBI beam (not applied; findings)

Isolated clamped–guided lintel (ln 2.0 m, h 1.5 m, tw 0.6 m), ShellMITC4 stiffness relative to a 64×48 mesh:

| Mesh | Stiffness ratio | Note |
|---|---|---|
| 2×1 (V156) | 1.418 | |
| 2×2 | 1.418 | the 1 m wall mesh: refining through the depth does not help |
| 4×2 | 1.187 | |
| 4×3 | 1.148 | the 0.5 m wall mesh |
| 8×6 | 1.046 | |
| 16×12 | 1.013 | |
| TBI gross Timoshenko beam | 0.973 | |

In-building, under the same ESM forces:

| Variant | T1 / T2 / T3 (s) | Roof X / Y (mm) | Σ lintel shear, ESM X (kN) |
|---|---|---|---|
| SHELL, historical mesh | 2.415 / 1.702 / 1.225 | 132.9 / 317.7 | 246,298 |
| SHELL, 1 m wall mesh | 2.497 / 1.785 / 1.290 | 144.5 / 337.3 | 247,112 (+0.3 %) |
| SHELL, 0.5 m wall mesh | 2.522 / 1.813 / 1.321 | 148.4 / 343.1 | 249,232 (+1.2 %) |
| TBI, gross factors | 2.396 / 1.734 / 1.358 | 136.7 / 313.2 | 248,734 (+1.0 %) |
| TBI, TBI cracked factors (factor 10 links) | 2.397 / 1.954 / 1.865 | 166.3 / 313.6 | 211,338 (−14 %) |

What this shows:

- The total lintel shear under a force-controlled ESM is insensitive to the spandrel mesh (within 1.2 %), even though
  the isolated spandrel stiffness changes by 42 %. The shear is set by wall-rotation compatibility, which the walls
  govern.
- At equal (gross) stiffness, the TBI beam and the shell spandrel give the same lintel shear within 1 %. The −14 % of
  the TBI option comes from the cracked-stiffness factors (TBI Table 4-3 via `coupling_beam_hinge.stiffness_factors`),
  not from the element type.
- (b) therefore turns on which stiffness basis is wanted for design demand (gross, or the cracked factors). Both the
  shell and the TBI representations model the lintel as a coupling beam.
- Wall mesh density moves global stiffness, not lintel demand. Historical → 1 m → 0.5 m: T1 +3.4 % then +4.4 %,
  roof X +8.7 % then +11.7 %. The change converges (1 m → 0.5 m adds about 1 %).
- The 1 m mesh (maximum aspect 7.7) removes the pier web–flange hanging nodes, and its K stays well conditioned
  (κ₂ 6.7e6 for 85,326 equations).

Recommendation for (a): adopt `wall_max_cell_size_m = 1.0` for the global response (periods, drift, base shear).
Lintel demand would not change. Not applied: the lintel plan, the TBI builder and launcher 44 accept only 2-panel or
4×2 lintels, and the 1 m mesh gives 2×2. Accepting it is a separate builder change that needs your approval.

### Update, 2026-12-21: code support for the 1 m mesh (user-approved "Adopt 1 m wall mesh")

- `lintel_beam_hinge_plan` now reads the header from the lintel cells when there is no `regular_grid_m`. Two panels
  give the legacy 2×1 path. Four panels give a 2×2 header, verified by `_header_stations(columns=2)` (planar, uniform,
  complete). The two-metre rule stays for the regular 1 m grid only. All 100 lintels of the 1 m export verify.
- `coupled_wall.analyse` sets the sparse static system before the eigen call. The builder's default profile system
  overflowed on 19,703 nodes ("too many entries for profileSPD"). Historical-mesh results are unchanged:
  TBI X dc_base 0.8772 now vs 0.8773 before, and that run used 30 modes and the old arms.
- TBI on the 1 m mesh (FE check): 85,926 equations, κ₂ 2.8e7, K verified to 2.6e-9. V/(k·ln·θ) over 100 lintels
  is 0.979 to 0.987 (median 0.985); on the historical mesh it is 0.973 to 0.991.
- Building response, TBI cracked on the 1 m mesh: T 2.480/2.025/1.893 s, roof X/Y 177.4/333.3 mm. Σ lintel shear
  under ESM X is 214,059 kN (211,338 kN on the historical mesh).
- Launcher 44 (12 modes, ULS spectrum file of this study):

  | Mesh, lintel | dc_base X | Wall shear share at base X | RSA base shear X (kN) | Lintels needing diagonals |
  |---|---|---|---|---|
  | historical, SHELL | 0.936 | 0.809 | 22,834 | 96 |
  | 1 m, SHELL | 0.953 | 0.697 | 22,141 | 96 |
  | historical, TBI | 0.877 | 0.716 | 20,683 | 92 |
  | 1 m, TBI | 0.906 | 0.585 | 20,178 | 92 |

  With the finer mesh, the walls carry less of the base storey shear and the coupling degree rises. The diagonal
  trigger count does not change.
- Not changed: `Saved_Project_V156` (its config, mesh and model data, which tests and demand evidence are bound to), and
  the ETABS comparison preset. ETABS leaves straight walls unmeshed (`Wall Auto Mesh` = Default), so the 1 m mesh is
  an OpenSees refinement, not an ETABS match. See `docs/source/components/model/etabs_comparison_preset.py.md`.

## (d) Launcher 38 without sparse `printA` (not applied; feasibility)

The element-by-element assembly reproduces the OpenSees ESM X solution as follows:

| Model | Equations | Assembly time | Solution match |
|---|---|---|---|
| SHELL, historical mesh | 38,040 | about 5 s | 2.0e-11 |
| TBI | 40,440 | about 6 s | 2.4e-10 |
| SHELL, 1 m mesh | 85,326 | about 11 s | 1.5e-10 |

It handles ShellMITC4, ElasticBeam3d and ElasticTimoshenkoBeam3d directly from their resisting forces, zeroLength
from its material tangents, and rigid-diaphragm constraints by transformation. It is valid only for a linear, unloaded
state. A nonlinear tangent at a loaded state needs the element tangents, which this build does not expose. Feasible
as a fallback for elastic conditioning reviews; implementing it in `stiffness_conditioning` is a separate change.

## Literature

No literature value was changed. The link factor is a numerical modelling parameter, chosen here from the sensitivity
above. Background on penalty-type constraints and conditioning: Cook, Malkus, Plesha and Witt (2002), *Concepts and
Applications of Finite Element Analysis*, 4th ed. Cited as general background; not in the repository register and not
quoted.
