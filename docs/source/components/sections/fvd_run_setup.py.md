# fvd_run_setup.py

[REF L017 Malik and Kolay 2023 doi:10.1002/tal.2003 Eq. 5]

Run-readiness steps for the proposal written by `fvd_outrigger_integration`. It never edits an existing overrides file.

| Function | Purpose |
|---|---|
| `damper_velocity_amplitude(history, cos_phi)` | omega*u0 = max abs diagonal axial velocity / cos phi, from a linear alpha=1 run |
| `check_lot_conflict(proposal, run_overrides)` | refuse mixing with another FVD/BRB lot in one run (one source per component) |
| `check_roles_in_candidates(proposal, csv)` | every proposed frame is CO in the repo topology candidate CSV |
| `finalize(proposal, Cd, reviewer, note, date)` | records a named reviewer's sign-off, fills Cd, validates each assignment with `mapping_audit.validate_device` under strict single-source |

Limitations: `finalize` records a human decision and reviews nothing itself; the velocity helper does not run the linear case; SOFTWARE_ONLY, no native result, no engineering acceptance.
