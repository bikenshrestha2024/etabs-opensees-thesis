# 2026-12-12 Input identity guard and outrigger storey register

- Model/tool: Claude Sonnet 5.5 (session label), Claude Code cloud session
- Why: a run could analyse a different ETABS export than the analyst intended (storey 3 against 23), and nothing in the run said so.
- Added: `components/model/input_identity.py`; `direct_existing_model` prints `[INPUT IDENTITY]`, stores `input_identity` in the preflight manifest and takes `--expect-outrigger-storey`; `brace_lot_plan.published_range_check` (L042 Table 6, 25-storey ranges, secondary); register `docs/validation/OUTRIGGER_STOREY_DATA_REGISTER.md`; tests `tests/test_input_identity_20261212.py` and storeys 3 to 23 in `tests/test_brace_lot_plan_20261210.py`.
- Correction: the replays ran the storey-3 model, not storey 23 as stated earlier in the session.
- Not done: GUI display of the identity, a storey-13 conversion and run, reading the WCEE 2012 and other leads (host blocked). Solver results are not engineering acceptance.
