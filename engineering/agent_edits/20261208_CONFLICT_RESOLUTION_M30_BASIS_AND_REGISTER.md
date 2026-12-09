# 2026-12-08 conflict resolution (model label: UNKNOWN)

Scope: conflicts listed from the minimum-NLTHA-inputs worksheet. Decisions by the user: nominal M30/Fe500 drives the full NLTHA; device values follow the documented sizing procedure once a native modal run exists.

| Item | Finding | Action | Evidence |
|---|---|---|---|
| Wall Ec 24000 / ft 2.0 vs grade Ec 27386.1 / ft 2.4961 | Real: with the M30 basis and OPENSEES_CONCRETE_GRADE unset the nominal card was used | M30 basis now derives from IS 456 grade M30 (research_building_materials.py) | tests/test_m30_basis_grade_consistency_20261208.py (RED then GREEN) |
| SteelMPF cR1 18.5 vs 0.925 | Not a conflict: 18.5 is the printed a1, cR1 = a1/R0 = 0.925 | Locked by test, no value change | same test file |
| GUI fc 35 / fy 550 vs M30 card 24 / 500 | Research path already overrides the GUI config and restores it; user chose M30/Fe500 | Recorded: project-committed 35/550 and wall detail fy 550 are NOT used in M30 runs | this file |
| Wall rho 0.0074 / 0.005 | Card values are not what the building run uses; building rho comes from WALL_REINFORCEMENT_LAYOUT (O20@200, two curtains, user detail 2026-10-21) | Worksheet corrected; still confirmation-pending against ETABS | components/sections/definitions.py |
| BRB core area / yield length, FVD Cd / K | Need native modal demands | PENDING: size_fvd_harmonic_coefficient and BRB yield-length ratio after a native modal run | not executed |
| Brace 345 MPa, axial only | Needs ETABS brace grade | PENDING | not executed |
| Rayleigh on committed stiffness with P-Delta | Needs a native run to measure the ratio | PENDING; modal option and region scope already exist | not executed |

Tests: full suite after change, 4348 passed, 5 failed. Four failures are environment or ordering (tkinter missing, stand-in module); test_nltha_literature_use_map failed only because line numbers moved and was regenerated (tools/audit_nltha_literature_use.py), now passing. Native ETABS/OpenSees runs: PENDING. A solver pass is not engineering acceptance.
