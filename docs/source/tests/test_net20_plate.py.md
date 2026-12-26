# NET20_406 transfer regression

[Tests](../../../tests/test_net20_plate.py) · [Implementation notes](../components/nbc105/net20_plate.py.md)

Run `python -m pytest tests/test_net20_plate.py`. No solver or native application is required. The examples cover the following independent checks.

- A compression and moment pair gives a directly calculable bearing-strip force. Reversing the actions moves this force to the collector tension route. The other four components remain in the stud grid.
- All 64 sign combinations of six independent modal radii must fit inside the support bounds. A pure couple creates local pull despite zero net normal load.
- Pure vertical plate force reproduces the reference per-face pryout calculation. The web strength target is distinct from an applied cut.
- A two-case joint example detects mixing forces across separate signed cases. The roof has zero wall continuation.
- Reactions include horizontal lever-arm moments at the raft underside. The assumed field reinforcement, full-contact pressure range, loss-of-contact flag and modal pressure bound are deterministic.
- A tangent replay is preferred only when every support case agrees. A changed CHS20 reinforcement file cannot fall back to a legacy schedule.
- The public entry point rejects an incompatible or incomplete study.

The tests establish arithmetic and bookkeeping. Geotechnical adequacy, project-design acceptance and the physical connector detail remain open.