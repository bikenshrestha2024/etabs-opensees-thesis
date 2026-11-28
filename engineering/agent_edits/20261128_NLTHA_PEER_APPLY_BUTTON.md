# Readiness window: apply PEER research material in place (2026-11-28)

Read-first triad read. User asked for a button; chose in-place with backup and USER_DECLARED trial review. Model label: Claude Sonnet 5.5.

Added `apply_peer_research_material` / `restore_peer_apply` and a confirmed button in `components/model/readiness_gui.py`. 4 tests in `tests/test_peer_apply_in_place.py`. The GUI button itself was not run (no display here); the functions were tested on temp folders only.

Limits: PEER specimen values are a research transfer, not project calibration; web-only, no boundary region, no FVD/BRB data. Readiness approval and the 16 checks stay with the user. Old modal/gravity evidence no longer matches the new config hash. No native acceptance claimed.
