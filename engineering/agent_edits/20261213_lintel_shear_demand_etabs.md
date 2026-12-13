# Lintel shear envelope from ETABS spandrel forces (20261213)
Model: Claude Sonnet 5.5 (session label)
Branch: main (user asked to commit to main)
Files: tools/lintel_shear_demand_from_etabs.py, docs/source/tools/lintel_shear_demand_from_etabs.py.md, tests/test_lintel_shear_demand_20261213.py, engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json and .csv (derived values only; the xlsx is not committed).
Evidence: Storey_13_Spandrel_Forces.xlsx (8800 combination rows, 25 storeys x S1-S4): 84 of 100 lintels exceed the 896 kN diagonal trigger; maximum 3343 kN at Story3 (tau 3.71 MPa).
Limits: ETABS combination envelope as exported; spandrel-to-bay mapping unconfirmed; angle and bar layout absent; not a design; assembly.py, the 200 lintel panels and readiness flags unchanged. Pier forces uploaded but not used yet.
