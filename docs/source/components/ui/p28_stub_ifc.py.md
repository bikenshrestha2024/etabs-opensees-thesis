# P28 beam end extension trial for Revit

[Source](../../../../components/ui/p28_stub_ifc.py) · [Tests](../../../../tests/test_p28_stub_ifc.py) · [Reserve schedule](../nbc105/p28_beam_verify.py.md) · [IFC geometry convention](r90_revit.py.md)

Run `python -m components.ui.p28_stub_ifc "../outputs/Common480_SHS350x16_R90x14_P28"` after generation of the reserve beam schedule. For a dated study call `build(root, study / "Stubs")`. The only schedule input is the sibling Beam/Reserve_Beams.csv. Keep the three outputs in the same study directory.

## How to inspect the trial

Link Stub_trials.ifc once per building at the same origin and orientation as the matching P28 model. Filter the orange IFC2X3 proxies by ObjectType TRIAL_BEAM_EXTENSION. Use the TRIAL-F identifier or IFC GlobalId in Locations.csv to find a particular beam end. All 550 solids are common to M0–M6. Summary.csv records model and schedule digests and gross trial weight per layout. The seven rows represent separate alternatives. Do not sum them or link the same geometry seven times.

## Coordinates and limits

For each verified layout the exporter counts RC beam segments at each column node separately along X and Y. Only a single-sided incidence identifies a candidate termination. Both the beam end label and direction away from the adjacent node must agree with the schedule and the other six layouts. The far face is half the actual 1,100 or 1,250 mm column dimension from the node. The proposed 480 × 1,000 mm extension starts at that face with its top at the beam level. The extents in Locations.csv are global metres. Stub length and the margin against the projected hook requirements are separate quantities in mm.

The exporter recomputes each [hook trial](../nbc105/size480_cages.py.md) from both face schedules. The underlying basis is Nepal NBC 105:2025 Annex A §4.4.2, Figs. 4-11 and 4-12, printed pp. 72–73. The extension is a study assumption. The test detects overlap between extension envelopes. It provides no bar fit, clearances to other systems, confinement, development, strength or construction approval.

The saved trial has 22 extensions per floor from 200 to 325 mm. Gross volume times 25 kN/m³ gives 1,719.6 kN per layout before any deductions. Export does not add gravity, stiffness or seismic mass to the building. The geometry must be reconciled with slabs, adjacent framing, services and envelope drawings before updating loads.
