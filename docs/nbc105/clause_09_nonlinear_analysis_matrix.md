# NBC 105:2025 Section 9 integration

Government of Nepal, Second Revision, printed pp. 44–48 (PDF pp. 67–71). Supplied PDF SHA-256 `9136fd6ca119f3536a4843c02516e791b1098e0275fa4c853c495c684c21ea1e`.

| Clause | Desktop check | Project evidence to verify |
|---|---|---|
| 9.1, 9.3 | Scope and direct-integration declarations | Structural post-elastic model and transient run |
| 9.2.1 | Gravity, bilinear behavior and both signs | Signed analysis and maximum response |
| 9.2.2–3 | First-mode pattern and roof center of mass | Mode and control point |
| 9.2.4–5 | From-zero capacity through ±150% of reviewed target | Both capacity curves and N2 or published target method |
| 9.3.1.1, .5 | 3D, significant inelastic mechanisms and structural hysteretic energy | Material and component validation |
| 9.3.1.2–4 | §5.2 gravity, P–Delta and inherent torsion | Load ledger, initial state and mass/rigidity layout |
| 9.3.1.6 | Conditional below-grade model and excitation | Foundation boundary and field excitation |
| 9.3.2.1–3 | 3D record-pair count, scaling interval, factor bounds and XY/YX; reference describes 2D minimum | Hazard compatibility, spectral fit and native runs |
| 9.3.2.4 | Limits from digitization and modal periods | Directional T1 and Tn90 and accepted step history |
| 9.3.3 and .1 | Complete pair envelope, exactly-seven review and §5.5.3 drift limits | Completed same-quantity pairs and design level drift |
| 9.3.3.2 | Entered inelastic deformation versus sourced material limit | Reviewed material-specific member acceptance |

The Windows converter and both Studio Analysis routes opened the [shared review](../source/components/ui/nbc105_section9.py.md). [Regression coverage](../../tests/test_nbc105_gui_clause_routing.py) verifies routing, pushover endpoints, the FVD-only structural-scope gate and drift source.
