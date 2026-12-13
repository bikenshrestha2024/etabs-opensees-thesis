# Outrigger storey data register (which floor each data set holds)

Storey numbers are read from the geometry (`components/model/input_identity.py`), not from file names. Study levels: 3, 5, 7, 9, 11, 13,
15, 17, 19, 21, 23 of 25 storeys (H = 95 m, storey height 3.8 m). The cap truss is always storey 25.

| Data set | Outrigger storey | z/H | Evidence | Status |
|---|---|---|---|---|
| `Worked_Example_V138/*/isolated_model` model data | 3 | 0.10 | `input_identity` label `OUTRIGGER_STOREY_3_OF_25`; lacks `OpenSees_Element_Connectivity.json` | historical |
| Container model folder used by the 2.4 to 3.0 s NLTHA replays and the lintel / coupon work of 2026-12-10 to 12 (`.../MESH_04/RUNS/RUN_20261210_220259_269ca7b3`, local scratch) | 3 | 0.10 | model data `OUTRIGGER_STOREY_3_OF_25`; connectivity source EDB `NEPAL - 3 - BELT TRUSS, OUTRIGGER CAP TRUSS - Copy.EDB` | local, not committed |
| `Saved_Project_V156` (model data and connectivity) | 23 | 0.90 | label `OUTRIGGER_STOREY_23_OF_25`; EDB `NEPAL - 23 ...` | immutable historical evidence |
| `engineering/lot_scenarios/storey3`, `engineering/proposals/*storey3*` | 3 | 0.10 | built from the V138 / storey-3 model | historical, keep |
| Area-inventory upload of 2026-12-12 (`Area_Integration_Inventory_37e62d63...zip`, local only) | 13 | 0.50 | CO 20, BT 36 at storey 13; CT 56 at storey 25; EDB `NEPAL - 13 ...` | source inventory was local. See the later [Storey 13 screen](../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md) for a local elastic baseline and isolated link replays |

Correction (2026-12-12): an earlier note in this session said the NLTHA replays used the storey-23 model. That was wrong; they ran the
storey-3 model above. The lintel and coupon findings therefore belong to storey 3, and nothing here transfers to the storey-13 model
until it is converted and rerun.

Rule for every run record: state the outrigger storey (`input_identity.label`) next to the model folder and source EDB, and pass
`--expect-outrigger-storey N` so a wrong export stops the run.

## Storey 13 lintel case

The [derived ETABS envelope](../../engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json) covers 100 lintels in the 25-storey building with its outrigger at Storey 13 and cap at 25. The [extraction record](../../engineering/agent_edits/20261213_lintel_shear_demand_etabs.md) identifies the original workbook and 8,800 combination rows. Only the derived CSV and JSON are available here. The declared levels do not authenticate the original workbook, EDB or assembled model.

The 100 derived rows agree across formats, cover the 25 × 4 locations and contain 84 values above the recorded 896.4 kN trigger. The extrema are 466.3 kN at Story23/S1 and 3,342.7 kN at Story3/S2. The labels in these rows refer to individual lintels. They do not move the outrigger.

| Lintel floor | S1 / W21 | S2 / W22 | S3 / W37 | S4 / W42 |
|---|---:|---:|---:|---:|
| Story13, Vu (kN) | 1,490.3 | 1,536.5 | 1,490.3 | 1,536.6 |

The 56 changed brace connections distinguish the intended mid-height case from historical V156 even where panel coordinates agree. No Storey 13 TBI periods, spectrum-based Vu or nonlinear histories can be inferred from that archive. The earlier [local screening work](../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md) used a different analysis scope. Its local export is absent from this checkout.

Use **Expected outrigger storey** in the nonlinear GUI or `--expect-outrigger-storey 13` in either the direct NLTHA or [lintel Vu CLI](../source/components/model/lintel_demand_opensees.py.md). Both check the selected geometry. A mismatched ETABS case stops hinge sizing and suppresses reference deltas even without a declared target.

## Storey-position literature for a 25-storey building
`placement_check` keeps Malik 2023 (damped 0.6 to 0.9, conventional 0.65 to 1.0). `published_range_check` adds the storey-dependent
Table 6 ranges quoted by the L042 review (secondary summary, ref. [14] there, not re-read): for 25 storeys drift 0.30 to 0.60 and
fundamental period 0.20 to 0.52 of H, an elastic-outrigger criterion. Mid-height (0.50) sits inside both; storey 13 is therefore
supported as a mid-height study position by that range, and storeys 3 (0.10) and 23 (0.90) lie outside it.
Unread leads from a web search, not registered and not used for any value: WCEE 2012 paper 5217 (20 and 25 storeys, nonlinear time history,
reports an optimum in the upper levels), Tavakoli et al. (BRB outrigger, 0.45H to 0.65H on an energy criterion), a 32-storey RC study
(0.375H for deflection and period, mid-height for drift). Upload the PDFs if you want them read and registered.
