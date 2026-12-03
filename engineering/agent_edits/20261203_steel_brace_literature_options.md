# 2026-12-03 steel brace literature options

Model label: UNKNOWN (not observed).
Changed: verified_source_values.py (+31 keys, Uriz & Mahin L053 and Karamanci & Lignos L090); new components/sections/steel_brace_models.py (two single-source brace options); source_purity.assess brace_option argument; register rows S02-S04; consumer mapping; tests/test_steel_brace_models.py; docs guide.
Not changed: building model (still corotTruss Steel01), source EDB, any default, any card.
Evidence: native OpenSeesPy checks on a pin-ended HSS test member only. Not engineering acceptance, not native building evidence.
Open: L090 fatigue equation number not recorded in the index; Karamanci arrangement not read in full.
