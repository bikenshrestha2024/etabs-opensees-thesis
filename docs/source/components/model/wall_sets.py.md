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

## Object-by-object check against the ETABS label tables

`engineering/model_candidates/wall_pier_spandrel_labels_etabs.json` records the
ETABS label of each of the 375 wall objects. It joins *Area Assignments - Pier
Labels* and *Spandrel Labels* to *Wall Object Connectivity* from the user's
Assignment export (source file SHA-256 stored in the register). `compare_with_etabs_labels`
and `test_every_wall_object_has_the_same_etabs_pier_or_spandrel_label` compare it with
the model sets.

* ETABS defines pier labels P1 to P15 but assigns only P1 (75 objects), P2 (125) and
  P3 (75). S1 to S4 hold 25 objects each. No wall object is unlabelled.
* The model sets P1, P2, P3 and S1 to S4 contain exactly the ETABS objects. All 375
  wall object IDs match, and every model object's top elevation equals its ETABS
  story top (Storey height 3.8 m).
* Wall-line pieces map to ETABS wall bays: P1.1 = W11, P1.2 = W1, P1.3 = W6,
  P2.1 = W9, P2.2 = W2 + W3, P2.3 = W5 + W8, P3.1 = W12, P3.2 = W4, P3.3 = W7.
* The Storey 13 *Pier Forces* and *Spandrel Forces* exports use exactly the labels P1, P2, P3
  and S1, S2, S3, S4 over 25 storeys.

The model data used is the preserved V156 geometry, so this confirms set membership
and storey elevations only. It is not a solver, load or stiffness check.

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

The dialog is in [opensees_studio_wall_sets.py](../ui/opensees_studio_wall_sets.py.md).
