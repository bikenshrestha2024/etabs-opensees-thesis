# lintel_beam_hinge.py — Optional beam-plus-shear-hinge lintel (default OFF)

**Python source:** [components/model/lintel_beam_hinge.py](../../../../components/model/lintel_beam_hinge.py)
**Current Git blob SHA:** 1c8ed5023fd3391f382c27285d014e8a27b61037
**Review status:** Source content was inspected for these specific behaviors. The single-lintel deflection test and full-building elastic modal check ran. Full nonlinear verification remains open.

## What this file currently implements
`OPENSEES_LINTEL_BEAM_HINGE=TBI|NAISH` (read inside `assembly.py`, elastic and nonlinear modes) replaces each 2-panel lintel wall object listed in `engineering/model_candidates/lintel_wall_objects.json` by two `ElasticTimoshenkoBeam` halves on the mid-height axis, a mid-span `zeroLength` shear hinge and six stiff `elasticBeamColumn` rigid links. The elastic stage uses a stiff mid-span spring. The nonlinear stage uses a `Hysteretic` envelope from `components/sections/lintel_diagonal_design.hinge_for_demand`: Vn = Vu/0.87 with Vu from `lintel_shear_demand_etabs_storey13_case.json` or the [checked modal result](lintel_demand_opensees.py.md), Naish 2013 Table 5 post-yield and TBI (or Naish) stiffness. Default (variable unset): the 200 `E_SFI_MVLEM_3D` panels are unchanged. It is mutually exclusive with `OPENSEES_LINTEL_ELASTIC_FACTOR`.

Modal input must include the verified seismic build audit in addition to the axis, gravity-isolation and input identity checks. Regenerate stale modal JSON with the current [lintel demand workflow](lintel_demand_opensees.py.md). The [ETABS envelope](../../../validation/OUTRIGGER_STOREY_DATA_REGISTER.md#storey-13-lintel-case) requires the correct outrigger levels, cap and storey count in addition to the original story and spandrel checks. Storey 13 is a declared reference case. The workbook and native model hashes remain unavailable for that historical reference. For newer [workbook extractions](../../tools/lintel_shear_demand_from_etabs.py.md), the supplied model data hash must also match. A mismatch blocks hinge sizing.

## GUI
The nonlinear time-history GUI has a "Lintel model" dropdown (shell panels default, coupling beam with TBI or Naish stiffness) and a preview button that reports how many lintels convert and the Vu range, building nothing. The choice is stored as `lintel_model` in the run config and the runner sets `OPENSEES_LINTEL_BEAM_HINGE` before the model script runs.

## Wiring choices
- Rigid links are elastic beams, not `rigidLink` MP constraints, because floor-level nodes may already be diaphragm slaves. Their tags (9,500,000+) are excluded from Rayleigh damping in `damping_regions.classify_elements`; the hinge is a `ZeroLength` and already excluded.
- The six original lintel nodes keep their mass and gravity: the mid-top node is tied to one side of the hinge and the mid-bottom node to the other, so these loads enter opposite halves. Read element tags from the current build report and element map.
- `element_map['AREA:<id>']` points at the nine new elements; `element_labels` carry categories LINTEL_BEAM, LINTEL_SHEAR_HINGE and LINTEL_RIGID_LINK.

## Explicit assumptions and known deficiencies
- The spandrel-to-bay map S1..S4 -> W21, W22, W37, W42 is USER-CONFIRMED (override with `OPENSEES_LINTEL_SPANDREL_BAY_MAP`). Keep all four values separate even when their rounded displays coincide. Overrides are explicitly labelled.
- fy 500 MPa (user-confirmed Fe500) and diagonal angle 33 degrees (assumed) are overridable with `OPENSEES_LINTEL_FY_MPA` and `OPENSEES_LINTEL_ALPHA_DEG`.
- The mid-span bending is continuous (only shear yields), Table 5 is used at ln/h 1.33 within its stated row, piers stay E_SFI. Elastic modal evidence does not validate nonlinear convergence.
- Candidate only: not an ETABS equivalence claim, not engineering acceptance; no readiness flag is changed.
