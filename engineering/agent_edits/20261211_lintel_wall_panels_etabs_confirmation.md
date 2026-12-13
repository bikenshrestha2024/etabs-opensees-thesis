# Failing wall panels traced to lintel wall objects in the ETABS export

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user.
- Added `docs/validation/20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md` and one HANDOFF open-item line. No runner, material, solver or model change.
- Result: panels 110469 to 110476 come from ETABS wall objects 831 to 834 (bay W42, 2.0 m x 1.5 m x 0.6 m, above a 2.3 m opening); 100 such lintel objects exist (W21, W22, W37, W42 on 25 storeys). L112 coupling-beam values NOT applied (PDF not available); cause and fix NOT established.
- Update: read L112 (added `LITERATURE/PAPER_DIGESTS/L112_digest.md`, regenerated the digest index) and tabulated candidate coupling-beam parameters in the confirmation note. No value registered in code, no model change; lintel ln/h = 1.33 is outside the paper's tested range.
- Update: read L180 (Vu, Li, Beyer 2014) and L181 (Galano, Vignoli 2000); added digests, two master-index rows, regenerated the literature lists, and added a low-aspect-ratio stiffness bracket to the confirmation note (0.15 stiff bound from L112; about 0.04 from L180 for l/d 1.0 to 1.5). Reinforcement type taken as diagonal by the literature default, not lintel data. The 0.30 replay was replaced by a 0.04 replay; no model default changed.
