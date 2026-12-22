# coupled_wall.py — coupled shear walls with openings: piers, coupling beams, degree of coupling

[REF NBC105-2025 §5.5.1.1, §6, §§7.2–7.5] [REF NBC105-2025 Annex A §5.5.2(a), printed p.78]
[REF L112 Naish, Fry, Klemencic and Wallace 2013 doi:10.14359/51686161, Table 5, via components/sections/coupling_beam_hinge.py]
[REF L046 PEER TBI Guidelines v2.03 Table 4-3, via components/sections/coupling_beam_hinge.py]

[`coupled_wall.py`](../../../../components/validation/coupled_wall.py) runs an elastic NBC 105:2025 analysis of an
assembled export in OpenSeesPy and reports, per storey, how the three wall piers and the four lintel stacks share
the earthquake load. It is a **screen**: earthquake load only, no gravity, no P-Delta, no accidental
eccentricity. Not engineering acceptance.

## Geometry (from the export, not from names)

| Item | Source |
|---|---|
| Piers P1, P2, P3 and spandrels S1–S4 | [`wall_sets.wall_sets`](../model/wall_sets.py.md) (geometry of the wall objects) |
| Lintel jambs, mid-span cut nodes, clear span, depth, thickness, E | [`lintel_beam_hinge.lintel_beam_hinge_plan`](../model/lintel_beam_hinge.py.md) |
| Cut levels | base z plus every diaphragm master z strictly between the base and the roof |

`geometry()` refuses a lintel whose jamb nodes do not belong to exactly one pier, or whose jamb has zero height.
The 44 shear-wall mesh points at the base stay shell nodes; nothing here adds or removes a support.

## Pier forces at horizontal cuts

For pier *i* and level *z*, the wall elements of that pier whose lowest edge lies at *z* are the cut. The action of
the part above on the part below is

f = − Σ eleForce (elements above the cut, at their cut nodes), with the moment taken about the gross-section
centroid of the cut (edge length × thickness).

N is positive in tension. The in-plane moment is My for X loading and −Mx for Y loading (`bending()`).
`cut_plan()` raises if an element has no single horizontal bottom edge or a pier has no element at a level.

## Coupling-beam shear

| Lintel model | Shear | Sign |
|---|---|---|
| `SHELL` (default wall shells) | vertical cut at mid-span: Σ eleForce[z] of the lintel panels left of the cut, at the cut nodes | force on the left half from the right half |
| `TBI`, `NAISH` (existing beam-plus-hinge candidate, `OPENSEES_LINTEL_BEAM_HINGE`) | − eleForce(spring)[z] of the mid-span zeroLength | same |

In the elastic stage the mid-span spring is rigid, so TBI and NAISH differ only through the beam stiffness
(L046 Table 4-3: 0.07 ln/h EcIg capped at 0.3, shear 0.4 EcAg; L112: 0.15 EcIg).

## Chord rotation

uz of each jamb = mean of its bottom and top node. End slope per side = −(u_axis,top − u_axis,bot)/(z_top − z_bot),
the in-plane rotation of the vertical jamb fibre. Then

chord = (uz_R − uz_L)/ln,  rotation = chord − mean(end slopes).

A rigid rotation of the whole wall group gives zero (unit test). For coupled walls this is the deformation
θ(1 + Lw/Lb) of Paulay and Priestley. On the real building it matched the TBI beam element's own deformation
within 1 % at storeys 1, 14 and 25.

## Degree of coupling

Equivalent static case only (one consistent load pattern):

DC = (M_group − Σ M_i)/M_group,

with M_group the overturning moment of all pier resultants about the area-weighted centroid of the cut and M_i the
moment of pier *i* about its own centroid. The difference is the couple of the pier axial forces, which is carried
by the lintels above the cut: for each pier N_i equals the sum of the beam shears it receives above the level
(exactly, in a structure of walls only; see `beam_transfer_ratio` for the real building where slabs and the
outrigger also transfer axial force). A row whose wall overturning has the opposite sign to the applied
overturning (near an outrigger or cap truss) is marked `WALL_OVERTURNING_REVERSED`; a row where the walls carry less
than 5 % of the applied overturning is marked `WALL_OVERTURNING_SMALL`, because DC is then a ratio of two small
numbers. Both are left out of the maximum and the DC plot. The 5 % is a reporting threshold, not a code value.

## Load cases

* **ESM** ([`code_basis.calculate_esm`](../equivalent_static/code_basis.py.md), NBC §6) at the diaphragm masters,
  from the export's ESM storey weights. For this tall building ESM is diagnostic only (§3.2.1); it is used for DC
  because DC needs one load pattern.
* **RSA**: per mode and direction one static solve with Γ Sa M φ, as in
  [`lintel_demand_opensees`](../model/lintel_demand_opensees.py.md); CQC (§7.4); the §7.5 force scale from
  [`clause_07_modal_response_spectrum.force_scale_factor`](../nbc105/clause_07_modal_response_spectrum.py.md).
  Forces are scaled; rotations are not, and are multiplied by Rμ for ULS (§5.5.1.1,
  `uls_design_deflection`). Modal mass below 90 % is reported, not hidden.

The eigen solve uses the existing solver chain; the 33 Hz check is applied.

## Coupling-beam screens

* **Diagonal trigger**, NBC Annex A §5.5.2(a): τ = V/(tw D) > 0.1 √fck · Ls/D, by
  `annex_a_rc_detailing.coupling_beam_diagonal_required`.
* **Rotation**, hinge models only: `lintel_diagonal_design.hinge_for_demand` gives the candidate Vn = Vu/0.87 and
  Naish Table 5 a and b. The yield rotation is Vn × (rotation/V) of the model itself, because in the assembled
  building the beam is about 2.6 times stiffer than V/(k ln) (see the edit record). Plastic = max(0, θ_d − θ_y).
  Labels `ELASTIC`, `WITHIN_A`, `BETWEEN_A_AND_B`, `BEYOND_B`.

  Because Vn is demand-based, θ_d/θ_y = Rμ · 0.87 / scale (≈ 2.7 for Rμ 3.5 and scale 1.1) for every beam. The
  screen therefore always shows plastic ≈ 1.7 θ_y; it tells how the plastic rotation compares with a and b, not
  whether the beam yields. It is **not** a capacity check: the provided diagonal steel decides that.
* `SHELL` lintels: `NOT_APPLICABLE_SHELL_LINTEL` (a gross shell rotation is not on the same basis as the hinge
  backbone).

## Material values

* fck: from the lintel material grade name (`M45` → 45 MPa) unless `--fck` is given. The 55.8 MPa in older files
  is an unverified candidate and is not used by default.
* fy: `lintel_beam_hinge.FY_MPA_DEFAULT` = 500 MPa (Fe500, user confirmed). α: `ALPHA_DEG_DEFAULT` = 33° (assumed).

## Functions

`fck_from_material`, `bending`, `geometry`, `cut_plan`, `measure`, `flatten`, `coupling_rows`, `spectrum_config`,
`esm_forces`, `analyse`, `lintel_rows`, `pier_rows`, `run_export`. `run_export` builds inside a temporary folder,
writes the element map to scratch, checks the model identity before and after, and always calls `ops.wipe()`.

## Finer wall meshes

`analyse` sets the sparse static system (`_static_setup`) before the eigen call. The builder's default profile
system overflows on the 1 m wall mesh (19,703 nodes). The eigen solve itself is PythonSparse in both cases, so
historical-mesh results do not change. Lintel cut nodes come from the centre header station when the plan has
`header_stations` (4×2 regular grid or 2×2 wall mesh).

## Limits and next step

No gravity, P-Delta or accidental eccentricity. Elastic only. The NLTHA step (recorders for the wall cuts and lintel
springs on the existing runner) is a separate task.
