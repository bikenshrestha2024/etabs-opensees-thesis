# NLTHA readiness: auto-create unapproved draft on Run (2026-11-28)

Read-first triad read. User asked "make NLTHA model ready" after Run stopped at "Select or enter model readiness json". Model label: Claude Sonnet 5.5.

Change: `ensure_readiness_draft` in `components/model/readiness.py`, called from the NLTHA Run handler when the readiness field is blank. 5 new tests in `tests/test_nltha_readiness_auto_draft.py`.

Not changed: approval flags, material file, wall FSAM tags, parameter review (project data and human decisions). Supplied evidence config: `nonlinear_materials_file` empty, `nonlinear_wall_fsam_tags` empty, `nonlinear_parameters_reviewed` false. No claim of NLTHA readiness or native acceptance. The model script was not available in this session, so no SHA binding was made.
