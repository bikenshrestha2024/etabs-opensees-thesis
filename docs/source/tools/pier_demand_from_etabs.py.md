# pier_demand_from_etabs.py — Pier force envelope and boundary-element stress screening

**Python source:** [tools/pier_demand_from_etabs.py](../../../tools/pier_demand_from_etabs.py)
**Current Git blob SHA:** d68dd20949947f66c496adbe7c3c06885f14888c
## Boundary stress checks

The [Storey 13 case](../../../engineering/model_candidates/pier_demand_etabs_storey13_case.json) contains 75 ETABS combination envelopes. P1 and P3 are the outer sections. P2 is central. Their historical section areas are 6.0, 8.4 and 6.0 m². The supplied workbooks match the rounded demands. A matching model digest is unavailable. The section reconstruction repeats the lowest-storey thin-wall section by centroid X and neglects corner overlap. Check effective widths, axes and changing section properties independently.

DUDBC, Government of Nepal, *NBC 105:2025, Seismic Design of Buildings in Nepal*, second revision, Annex A §5.3(1), printed p. 78 (PDF p. 101). No DOI stated. Use extreme compression in a gross linear elastic model under gravity plus earthquake. Trigger **above** 0.20 fck. An existing boundary can stop **below** 0.15 fck. See the [boundary rules](../components/nbc105/annex_a_rc_detailing.py.md).

The archived candidate assumes 55.8 MPa, giving 11.16 and 8.37 MPa. Confirm characteristic strength independently. A specimen peak stress cannot establish fck. The following results use the original rounded loads and section assumptions.

| Pier | Axial compression alone above 11.16 MPa | Both independent-maxima axis screens above 11.16 MPa |
|---|---|---|
| P1 | Storey 1 (11.56 MPa) | 1–12 and 14 |
| P2 | None | 1–8 and 13 |
| P3 | Storeys 1 and 2 (12.35 and 11.37 MPa) | 1–12 and 14 |

The archived maxima of P, M2 and M3 can occur in different combinations or at different ends. The lower and upper fields retain the two sorted axis estimates, each calculated from independent maxima. Neither constitutes a concurrent stress. This corrects the former continuous storey ranges. Do not interpret the gaps as permission to discontinue confinement. All final boundary decisions remain open.

## Reproduce a model-specific screen

Run `python tools/pier_demand_from_etabs.py --help`. Supply the native Pier Forces workbook, matching `--model-json`, `--expect-outrigger-storey`, verified `--fck` in MPa and a new `--out-json`. Verify the lintel source-object register and pier labels before use. The tool checks kN and kN-m, model identity and fingerprints. The analyst must verify that the workbook comes from the same model.

Repeat `--concurrent-case` for each identified signed linear gravity-plus-earthquake combination. The tool rejects Max/Min rows and keeps signed axial force, both moment magnitudes and station together for each selected row. Axis 1 assigns M3 to Ix and M2 to Iy. Axis 2 reverses the assignment. The bounding-box method adds absolute bending contributions for each row and assumes centroidal principal axes. It can overestimate stress in a nonrectangular section. Confirm the real axes and extreme fibres before using the result. For individual checked wall evidence, use the [model-bound review](../components/nonlinear_time_history/wall_boundary_mapping.py.md).

## Storey 13 comparison restriction

The original ETABS force tables reproduce the published envelopes, including a duplicated earthquake combination. The archived data are for historical comparison only. See the [signed case check](../components/validation/etabs_wall_combinations.py.md) before regeneration.
