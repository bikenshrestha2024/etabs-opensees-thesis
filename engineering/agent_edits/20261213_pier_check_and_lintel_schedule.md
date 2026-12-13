# Pier-force check and proposed diagonal schedule for all lintels (20261213)
Model: Claude Sonnet 5.5 (session label)
Branch: main (user asked to commit to main)
Files: tools/pier_demand_from_etabs.py, tools/lintel_shear_demand_from_etabs.py (schedule added), docs for both, tests/test_pier_demand_20261213.py, engineering/model_candidates/pier_demand_etabs_storey13_case.json and lintel_shear_demand_etabs_storey13_case.json/.csv (derived values; the xlsx files are not committed).
Evidence: Storey_13_Pier_Forces.xlsx and Storey_13_Spandrel_Forces.xlsx. Piers: gross-section stress above 0.2 fck (NBC 105:2025 Annex A 5.3) at storeys 1-14 (P1, P3) and 1-13 (P2) even at the lower bound. Lintels: proposed diagonals for all 100 (4 to 10 bars of D25-D32 per group), none outside 16 bars.
Limits: pier labels and local axes assumed, lowest-storey section for all storeys; alpha 33 degrees and fy 500 MPa assumed; schedule unreviewed; assembly.py, the 200 lintel panels, the model and readiness flags unchanged.
