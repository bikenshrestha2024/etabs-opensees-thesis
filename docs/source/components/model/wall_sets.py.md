# Wall pier, spandrel and coupling-beam sets

[Source](../../../../components/model/wall_sets.py)

Selects groups of wall objects and gives each group its own modelling mode.
The groups come from the assembled OpenSees model geometry, not ETABS labels.

| Set | Meaning |
| --- | --- |
| `S1`–`S4` | Spandrel sets: the 100 lintel wall objects of the reviewed register, grouped by the user-confirmed map S1–S4 = bays W21, W22, W37, W42 (confirmed 2026-12-13). |
| `P1`, `P2`, `P3` | ETABS piers: the non-lintel SHEAR WALL objects joined by shared mesh nodes, ordered left to right by plan-extent centre (user-confirmed labels, 2026-12-13). Each is an H-shaped section: a Y wall plus an X pier at each end. |
| `P1.1`… | Wall-line pieces of an ETABS pier: objects on one axis-aligned wall line whose plan intervals touch or overlap. Use them to select part of a section. |
| `CB1`–`CB4` | Pier + coupling-beam sets: spandrel set Sk plus every pier set sharing at least one mesh node with it. |

A wall object not on an axis-aligned line, a wall-line piece spanning two
connected sections, or a registered lintel missing from the model stops the
grouping with an error.

## Check against the ETABS labels

`tests/test_wall_sets.py::test_sets_match_the_etabs_pier_and_spandrel_labels`
compares the sets from the preserved `Saved_Project_V156` model geometry with the
committed ETABS pier sections (`engineering/model_candidates/pier_demand_etabs_storey13_case.json`).
It is a geometry check only; the V156 data is not matching active code and nothing
here is a solver or load check.

| Set | Plan x (m) | Plan y (m) | ETABS section x range | Lowest-storey length × t | ETABS area |
| --- | --- | --- | --- | --- | --- |
| P1 | 6–8 | 6–12 | 6–8 | 10 m × 0.6 m | 6.0 m² |
| P2 | 10–14 | 6–12 | 10–14 | 14 m × 0.6 m | 8.4 m² |
| P3 | 16–18 | 6–12 | 16–18 | 10 m × 0.6 m | 6.0 m² |

The model has 375 wall objects: 275 pier objects (11 per storey) and 100 lintels
(4 per storey). S1–S4 hold 25 lintels each (bays W21, W22, W37, W42), spanning
2.3 m to the top of Storey 25 (95 m), the 1.5 m lintel above a 2.3 m opening
height. CB1 = S1 with P1 and P2, CB2 = S2 with P2 and P3, CB3 = S3 with P1 and P2,
CB4 = S4 with P2 and P3. The ETABS pier and spandrel *assignment* tables
("Area Assignments - Pier Labels" and "Spandrel Labels") are not in the repository,
so pier labels are matched through the confirmed left-to-right order and the
pier section geometry, not by an object-by-object ETABS label listing. Export those
two tables from the ETABS EDB to compare object by object.

## Modes

* **NONLINEAR** (default): the existing wall panels. Nothing is stored.
* **ELASTIC × f**: an `ElasticMembranePlateSection` with E scaled by f in (0, 1],
  the existing elastic lintel candidate (default factor suggestion 0.15 from the
  effective bending stiffness reported for L112, Naish et al. 2013; see the
  [lintel note](../../../validation/20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md)).
  It removes wall capacity from those objects. It is a model hypothesis, not
  ETABS equivalence and not engineering acceptance.

A per-set beam-plus-hinge mode is not offered. The hinge option still applies to
all lintels through `OPENSEES_LINTEL_BEAM_HINGE` and cannot be combined with
elastic sets. Using `OPENSEES_LINTEL_ELASTIC_FACTOR` together with saved set modes
is refused.

## Storage and use

`save_selection` writes `Wall_Set_Modes.json` beside the export, bound to the
SHA-256 of `OpenSees_Complete_Model_Data_V118.json`. Overlapping sets (for example
`CB1` and `P01`) must carry the same factor. The assembly reads the file in a
nonlinear build (`load_factors`) and logs `[WALL_SET_ELASTIC]`; each affected element
keeps `lintel_elastic_candidate_factor` in its label. A changed model refuses the
saved file. Existing results do not change. Rebuild the nonlinear model.

The dialog is in [opensees_studio_wall_sets.py](opensees_studio_wall_sets.py.md).
