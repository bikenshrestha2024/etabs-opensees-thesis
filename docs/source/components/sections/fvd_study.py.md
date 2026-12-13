# fvd_study.py

[REF L116 Tan 2014] [REF L017 Malik and Kolay 2023 doi:10.1002/tal.2003]

Enforces the order of the FVD placement-optimization study (Tan lot at the storey-3 outrigger first, then the Malik variant) and compares two runs. Reads a study JSON and a run ledger; writes only new files.

| Function | Purpose |
|---|---|
| `load_study(path)` | read the study; every `requires` must name an earlier run |
| `record_run(ledger, study, run, zip)` | record a completed run's response package SHA256; refuses re-recording |
| `check_order(study, ledger, run)` | refuse a run whose required runs are unrecorded or whose package changed |
| `check_single_lot(run, overrides)` | the run folder holds only its own lot, with the expected device count |
| `eta_levels(elevations, H)` | storeys inside Malik's eta 0.6-0.9 for the later placement scan |
| `diff_tables(a, b, keys)` | ratio B/A of numeric columns for matching rows |

Limitations: the ledger trusts the zip you record (it checks it exists and is unchanged, not that the run was valid); no solver is run; the ratio table is not engineering acceptance.
