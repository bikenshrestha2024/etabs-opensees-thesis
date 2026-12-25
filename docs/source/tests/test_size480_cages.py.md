# Size480 coordination tests

Run `python -m pytest -q tests/test_size480_cages.py`. Exercises include the tension trigger across states, stale force rejection, curved paths, lane placement, lap exclusions, starter reserve and GUI command. The [method](../components/nbc105/size480_cages.py.md) documents the separate private seven-layout run and its limitations.

The clearance tests cover individual vertical bars in both rings, wall intersections, hook-to-vertical separation, alternative projection and incomplete linear sources.

The shared schedule tests check column geometry, area and symmetry, end loads, orientation mismatch and stale reinforcement or configuration files.
