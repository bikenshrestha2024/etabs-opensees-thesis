# Edit record 2026-12-10: FVD lot 2 candidate, sign-off tool and container 0.5 s smoke runs

- Model: Claude Sonnet 5.5 (session label)
- Preflight: contract read; no gate loosened; no review flag set on the user's behalf (the user chose to sign `weight_reviewed` themselves).
- Added `components/sections/fvd_lot2_setup.py` (candidate lot from exported model data, named-reviewer sign-off, new-file-only CLI), `tests/test_fvd_lot2_setup.py` (4 tests; the reviewer string in tests is a mechanics test, not a project sign-off), docs stub, sections README entry.
- Added `engineering/proposals/fvd_tan2014_lot2_storey3/` with the UNREVIEWED candidate (20 CO diagonals, alpha 1, X Cd 734,889 / K 467,993; Y Cd 658,870 / K 455,211) and a README with the review caution (device capacity not checked; the published optimum implies very large forces).
- Environment: `pip install threadpoolctl` in the container, with the user's approval, because the sparse eigen solver imports it.
- Container 0.5 s smoke runs (baseline model, no devices; MESH_04 uploaded model; nonlinear walls; exploratory): see the findings file for results.
- Not done: no FVD run (needs the user's sign-off), no wall reinforcement mapping (needs the user's schedule), no fatigue qualification.


Container smoke results: see docs/validation/20261211_CONTAINER_0P5S_ALL_EVENTS_SMOKE.md (model label: Claude Sonnet 5.5, session label).
