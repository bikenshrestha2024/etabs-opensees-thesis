# Phased FE and stiffness check: openings, shear walls, whole building (V156)

Date: 2026-12-21. Diagnostic only. No model, builder, runner, mesh setting, EDB or workbook changed.
Status: DIAGNOSTIC, NOT ENGINEERING ACCEPTANCE. Native Windows re-run: PENDING.

## Set-up

- Source: `Saved_Project_V156` (read only), model data SHA-256 `e2afded883d157f522520990cfd9530660b886bac86a84c54ddb93f68d08aebb`.
  The checks ran on an assembled scratch copy.
- Build: `build_complete_model(mode="elastic", preload=False, limit_state="ULS")`, with the 32 physical supports
  (PHYSICAL_32). The 44 wall mesh points are not supported; the native edge transfer remains NOT_VERIFIED.
  Floors use rigid diaphragms (9,425 slave nodes, 25 masters).
- Lintel models: SHELL (default; spandrel = 2×1 ShellMITC4 cells) and TBI (`OPENSEES_LINTEL_BEAM_HINGE=TBI`,
  including the floor-tie release from PR #796).
- Static case: NBC 105:2025 ESM, X and Y, ULS, soil C, Z 0.35, I 1, Rμ 3.5, Ωu 1.4, Ωs 1.2, T1 2.0386 / 1.702 s.
- Node sets:
  - Phase 1, openings: the cells of the 100 lintel objects (4 spandrel bays × 25 storeys), the jamb lines of each
    opening over one storey, and the beam-hinge stations when TBI is on. That is 608 nodes for SHELL and 1,008 for TBI.
  - Phase 2: every shear-wall node (3,704 / 4,104).
  - Phase 3: every node (11,097 / 11,497).
- Scripts: `engineering/agent_edits/2026-12-21/opening-wall-building-fe-check.py` and
  `spandrel-shell-mesh-convergence.py`.

### How K was obtained

In openseespy 3.8.0, `printA('-ret', '-sparse')` returns `[]` for every sparse system (tested on UmfPack, SparseGEN,
SparseSYM, ProfileSPD, BandGEN and BandSPD), and no element exposes a stiffness response. So launcher 38
(`stiffness_conditioning.tangent_from_domain`) cannot form K for this building in this build. Reported, not changed.

K was assembled instead:

1. Element by element, from the resisting forces under unit nodal displacements. This is exact for these
   geometrically linear elastic elements at zero load.
2. zeroLength stiffness from its material tangents.
3. Reduced with the rigid-diaphragm transformation.

Check: solving K u = F for ESM X reproduces the OpenSees displacements to 2.0e-11 (SHELL) and 1.8e-9 (TBI). The
existing `stiffness_conditioning` functions (`diagonal_review`, `condition_sparse`/`condition_dense`, `asymmetry`)
were then applied to this K.

## Results

| Check | Phase 1 openings, SHELL | Phase 1 openings, TBI | Phase 2 walls, SHELL | Phase 3 building, SHELL | Phase 3 building, TBI |
|---|---|---|---|---|---|
| Zero, negative or non-finite diagonals | 0 | 0 | 0 | 0 | 0 |
| Asymmetry ‖K−Kᵀ‖/‖K‖ | — | — | — | 2e-16 | 2e-17 |
| Rigid-body residual (6 rigid motions, unsupported K) | ≤ 3e-16 | ≤ 2e-16 | ≤ 2e-12 | ≤ 2e-12 | ≤ 2e-12 |
| Diagonal contrast (max, per DOF type) | UX 3.2 | RY 4,070, UX 147 | 14 | RZ 5,440 | RZ 6.2e5, RY 8,140 |
| Scaled 1-norm condition of the block | 24 | 4.4e4 | 1.3e3 | 2.6e7 | 2.7e9 |
| Scaled 2-norm condition of K (eigen) | — | — | — | 2.6e6 | 2.0e8 |
| Largest stiffness jump within one element | UZ 29.5 | RX/RY 4,080 (link at slab) | 29.5 | 29.5 | 4,080 |
| Wall/opening cells with aspect ratio > 4 | 200 of 1,300 | 200 | 2,350 of 5,000 (max 23) | 2,350 | 2,350 |
| Hanging nodes on shell edges (edge hits) | 300 (diaphragm slaves) | 500 | 1,750 (150 free) | 1,750 | 1,950 |
| ESM X free-DOF imbalance flags (launcher 39) | 0 | 0 | 0 | 25 (frames only) | 25 |

The block condition numbers are 1-norm estimates. For a symmetric positive-definite K, the scaled 2-norm condition
of a principal block never exceeds that of the whole K.

### What holds

- **Symmetry, positive diagonal, rigid-body motion:** K is symmetric to round-off. Every diagonal is positive. All
  six rigid motions give zero force at every DOF of the unsupported K, so no element is non-objective and no spurious
  element (non-coincident zeroLength, wrong transformation) is present. At first a 0.2 relative residual appeared
  near the rotation axis; it was 0.011 kN for a 1-radian rotation, i.e. round-off against a small row-local scale.
  The script now normalizes by row stiffness × largest rigid amplitude.
- **Equilibrium:** K u = F holds to 1e-11 (SHELL). Launcher 39 flags 25 free DOFs, all at frame–slab nodes such as
  node 2237 (UZ 0.92 kN of 5,162 kN gross, 1.8e-4). These come from the PDelta column transformations
  (`assembly.py` line 1915): the one-step Linear ESM solve does not iterate the second-order term. No flags occur in
  the opening or wall sets.
- **Conditioning, SHELL:** a scaled 2-norm condition of 2.6e6 puts about 6.4 of 16 digits at risk. The weakest scaled
  modes are the building's own lateral sway and torsion (diaphragm masters and the flexible walls 430, 484, 557). They
  are physical, not numerical. The opening block is well conditioned (24) and carries only 6 % of the weakest modes.
- **Storey stiffness (ESM V/drift at the masters):** stiffness falls steadily with height. The NBC 105:2025 §5.4.1.2
  screen finds no soft storey in X or Y. Storey 24, above the storey-23 outrigger, has 0.62 (X) and 0.67 (Y) of the
  storey-23 stiffness. This is a stiffness change above the outrigger, not a soft storey under §5.4.1.2.

### What does not hold, or needs your decision

1. **The spandrel shell mesh is not converged.** The isolated V156 lintel (ln 2.0 m, h 1.5 m, tw 0.6 m, ShellMITC4 +
   ElasticMembranePlateSection) was run clamped at one end and guided at the other:

   | Mesh | k / k(64×48) | k / k(TBI Timoshenko beam) |
   |---|---|---|
   | 2×1 (V156 SHELL) | 1.418 | 1.457 |
   | 4×2 | 1.187 | 1.220 |
   | 8×6 | 1.046 | 1.074 |
   | 16×12 | 1.013 | 1.041 |
   | 64×48 | 1.000 | 1.028 |

   The bilinear membrane locks in in-plane bending when the mesh is coarse. As a result the SHELL spandrel is 42 %
   too stiff, and the shell model over-states coupling and lintel shear demand. The TBI Timoshenko beam is within 3 %
   of the converged continuum. This supports the TBI beam as the elastic basis for the coupling beam, provided its
   ill-conditioning (item 3) is handled.

2. **The wall mesh is coarse and has incompatible junctions.** The V156 config does not set `wall_max_cell_size_m`, so
   walls keep the historical coplanar lines. ETABS used a 1 m wall mesh. Consequences:
   - Wall cells up to 3.8 m × 0.1 m (aspect 23); 750 cells have aspect above 10. The existing
     `shell_mesh_quality` audit already records these figures.
   - 150 free hanging nodes on the vertical web–flange junctions of the piers. They sit at the lintel-soffit and
     lintel-top levels, beside the openings (25 storeys × 6 junctions). The flange does not see these web nodes, so
     vertical shear flow between web and flange passes only at the shared nodes. Under ESM X the vertical slip at these
     nodes reaches 0.31 mm, against 2.6 mm of vertical change along the same edge.
   - 1,600 wall nodes lie inside slab-cell edges, 300 of them at openings. They are tied only through the diaphragm
     (UX, UY, RZ), not in UZ or rotation. This is the same edge-transfer gap already marked NOT_VERIFIED for the
     44 wall mesh points.

   A scratch export with `wall_max_cell_size_m = 1.0` gives 10,650 wall cells, maximum aspect 7.7, and no hanging
   nodes on vertical wall edges. Against the current mesh:

   | | Current mesh | 1 m mesh | Change |
   |---|---|---|---|
   | T1 | 2.415 s | 2.497 s | +3.4 % |
   | T2 | 1.702 s | 1.785 s | +4.9 % |
   | ESM roof drift X | 132.9 mm | 144.5 mm | +8.7 % |
   | ESM roof drift Y | 317.7 mm | 337.3 mm | +6.2 % |

   The current mesh is therefore stiff-side and not converged. Two limitations: launcher 44 cannot run on the 1 m mesh
   (the lintel plan requires exactly 2 panels per lintel; the 1 m mesh gives 4), and the TBI builder accepts only
   2×1 or 4×2 headers.

3. **The TBI rigid links are penalty-stiff.** The links have A = 10 m² and I = 10 m⁴ (`RIGID_AREA_M2`,
   `RIGID_INERTIA_M4`). At the slab and jamb nodes they raise the rotational diagonals 4,000× above the adjacent shell.
   The effects:
   - the scaled condition of the opening block goes from 24 to 4.4e4;
   - the whole-building condition goes from 2.6e6 to 2.0e8;
   - the solve error grows about 90×, from 2e-11 to 1.8e-9.

   This is harmless for the elastic solve. It is a risk for Newton convergence and for force recovery in nonlinear
   runs with the 1e-8 displacement-increment test. Possible remedies, not applied: size the link stiffness to a fixed
   multiple (about 10²–10³) of the connected element stiffness, or replace the links with `rigidLink beam` MP
   constraints under the Transformation handler.

## Proposals for your decision

Follow-up sensitivity of all four: [20261221_TBI_RIGID_LINK_STIFFNESS.md](20261221_TBI_RIGID_LINK_STIFFNESS.md). (c) was applied there (rigid-link section factor 10); (a), (b) and (d) were measured, not applied.


- (a) Set `wall_max_cell_size_m = 1.0` (the ETABS wall mesh) for the thesis model. This requires the lintel plan and
  the TBI builder to accept the 2×2 (or 4×4) spandrel mesh it produces, and launcher 44 to accept more than
  2 panels per lintel.
- (b) Make TBI the coupling-beam basis for design demand, because the 2×1 shell spandrel is 42 % over-stiff. Keep
  SHELL only as a comparison, labelled as such.
- (c) Reduce the TBI rigid-link stiffness (or use MP rigid links), then rerun the conditioning check and launcher 44.
- (d) Give launcher 38 a fallback for openseespy builds without sparse `printA`, using the element-by-element
  assembly used here.

## Literature (general FE practice; not quoted, pages not checked)

- Cook, Malkus, Plesha and Witt (2002), *Concepts and Applications of Finite Element Analysis*, 4th ed., Wiley.
  Covers rigid-body and patch tests, conforming meshes, penalty constraints and conditioning.
- MacNeal and Harder (1985), "A proposed standard set of problems to test finite element accuracy", *Finite Elements
  in Analysis and Design* 1(1), 3–20. Covers in-plane bending locking and aspect-ratio sensitivity of low-order
  elements.
- Naish (2013, L112, already in the register), the coupling-beam modelling basis of the TBI option.

These are cited as general background. They have not been added to the repository literature register, and no value
was taken from them.
