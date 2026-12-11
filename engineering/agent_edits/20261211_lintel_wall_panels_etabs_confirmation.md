# Failing wall panels traced to lintel wall objects in the ETABS export

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user.
- Added `docs/validation/20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md` and one HANDOFF open-item line. No runner, material, solver or model change.
- Result: panels 110469 to 110476 come from ETABS wall objects 831 to 834 (bay W42, 2.0 m x 1.5 m x 0.6 m, above a 2.3 m opening); 100 such lintel objects exist (W21, W22, W37, W42 on 25 storeys). L112 coupling-beam values NOT applied (PDF not available); cause and fix NOT established.
