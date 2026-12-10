# 2026-12-10 L158 FVD design procedure registered
- Model label: UNKNOWN (not observed in session).
- Read-first contract: supports/mesh points, gravity 1.0D+1.0L, Table 5-1 seismic weight, solver, converter, damping model and model defaults untouched.
- Registered 11 reference-only values from L158 (alpha 0.3, drift targets, gamma, iterations, u_tot, stroke, added damping) and added l158_cd_update (Eq. 16) and l158_drift_cov; tests written first and seen failing (KeyError, then AttributeError).
- Checked: l158_rho matches printed Eq. 15 (and its existing test). The screening's K = rho*Cd is the paper's series damper-brace stiffness; it assumes u_tot equals the damper-axis amplitude.
- L158 stays PARTLY READ: Sects. 2.2, 3.2, 3.4, 7 read; results, IDA and references not read.
- Not done: no native run; V138 still lacks the 3 conversion files, so NLTHA --check-only stops at OpenSees_Load_Conversion_Audit.json. Engineering-Validation: SOURCE_CHECKED.
