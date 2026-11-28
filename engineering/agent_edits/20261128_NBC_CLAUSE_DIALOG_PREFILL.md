# NBC clause calculator: prefill, stale-result fix, hints (2026-11-28)

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported, see commit trailer).

Question: why were all clause-calculator values null, and improve the clause-wise tool. Read-first contract reviewed; no solver, assembly, g (9.81), gravity-factor or NBC ledger change.

Findings: (1) null is by design (required project values have no default and `dispatch.py` refuses to guess). (2) A real defect: the result pane kept the previous operation's BLOCKED text after switching to another clause or operation (screenshot: a clause 10 result under clause 4 `default_soil_type_d`).

Change: added `components/nbc105/project_prefill.py`, which fills height, storey heights and Table 5-1 seismic weights from the story ledger found under the chosen output folder, and gives a hint per missing value; the dialog prefills, clears the result on change, blocks null required values with hints before the solver call, and has a reload button. Guide, README link and registry row added. 12 new tests (8 behaviour, 4 source-wiring); the GUI was not launched here (no display).

Not established: that the ledger matches the model checked; any code compliance. Site values (district, Z, soil, importance) are still the user's to enter.
