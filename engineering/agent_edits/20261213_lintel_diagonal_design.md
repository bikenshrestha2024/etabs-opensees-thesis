# Lintel diagonal-reinforcement rule (20261213)
Model: Claude Sonnet 5.5 (session label)
Branch: claude/ml-surrogate-nltha-20261213, merged to main at the user's request
Files: components/sections/lintel_diagonal_design.py, docs/source/components/sections/lintel_diagonal_design.py.md, tests/test_lintel_diagonal_design_20261213.py, components/sections/README.md (57 modules).
Evidence: NBC 105:2025 Annex A 5.5.2(a) (existing repository function) and IS 13920:2016 Cl. 10.5.2(a) 1.74 and 0.1 from the verified-source register; trigger for the 2.0 x 1.5 x 0.6 m lintels at fck 55.8 MPa is 0.996 MPa, about 896 kN. 5 tests pass.
Limits: lintel design shear and diagonal angle are inputs (ETABS spandrel forces and bar layout are not in the repository); nothing designed or invented; not applied to the building model; assembly.py and the 200 lintel panels unchanged; no readiness flag changed. The uploaded Broberg SSRC 2019 paper (composite plate shear walls) was not used.
