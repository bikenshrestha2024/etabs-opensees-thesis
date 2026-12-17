# Wall pier, spandrel and coupling-beam sets

[Source](../../../../components/model/wall_sets.py)

Selects groups of wall objects and gives each group its own modelling mode.
The groups come from the assembled OpenSees model geometry, not ETABS labels.

| Set | Meaning |
| --- | --- |
| `S1`–`S4` | Spandrel sets: the 100 lintel wall objects of the reviewed register, grouped by the user-confirmed map S1–S4 = bays W21, W22, W37, W42 (confirmed 2026-12-13). |
| `P01`… | Pier sets: the other SHEAR WALL objects. Objects on one axis-aligned wall line whose plan intervals touch or overlap form one set across storeys. An opening keeps the piers on its two sides apart. |
| `CB1`–`CB4` | Pier + coupling-beam sets: spandrel set Sk plus every pier set sharing at least one mesh node with it. |

A wall object not on an axis-aligned line, or a registered lintel missing from
the model, stops the grouping with an error. Check the printed member counts and
height ranges against the ETABS model before relying on a pier set.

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
