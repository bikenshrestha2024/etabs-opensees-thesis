# CHS406 common beam and column end proposals

[Source](../../../../components/nbc105/chs406_ends.py) · [Basis, limitations and results](../../../validation/CHS406_ENDS.md) · [Tests](../../tests/test_chs406_ends.py.md)

Run `python -m components.nbc105.chs406_ends ../outputs/CHS406_NET45` with the project Conda interpreter after creating the common beam and column bars. The public entry point `build(study)` reads the beam ends, schedules, members and column types, checks their joint identities, and returns a one-row summary. It writes `Ends/Beams.csv`, `Ends/Columns.csv`, `Ends/Joints.csv` and `Ends/Summary.csv`.

The standard hook geometry calculation reuses the existing staggered-return search. The hoop search works in millimetres below the top of the joint. Each reachable plane retains one predecessor, since further placement depends only on the previous height and the remaining number of planes. The settings are trial dimensions for the saved M45 and Fe500 layout. No solver, beam schedule, column schedule or installed Studio is changed.
