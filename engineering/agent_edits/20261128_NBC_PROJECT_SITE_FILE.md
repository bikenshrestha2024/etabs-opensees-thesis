# NBC project site file (2026-11-28)

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported, see commit trailer).

Request: save district, municipality and Z once so the clause dialog can reuse them; the user's ESM log already showed Location=Kirtipur, soil C, Z=0.35 typed into the ESM tool. Read-first contract reviewed; no solver, assembly, g (9.81), gravity-factor or NBC ledger change.

Change: `components/nbc105/project_site.py` (validated save/read of `NBC105_Project_Site.json`, atomic write); `project_prefill.build_project_context` now includes saved site values; the clause dialog has a "Project site..." form; the ESM tool prefills empty Location/Z/soil/I from the file and saves them after a successful run (district and ward kept). Guide, README link, registry row added. 14 new tests (validation, roundtrip, overwrite, malformed file, context, wiring); the GUIs were not launched here (no display).

Not established: that Z matches Annex C for the municipality, or the soil class (4.1.3.1 needs Vs,30 above 40 m); both are the user's entries. No code acceptance.
