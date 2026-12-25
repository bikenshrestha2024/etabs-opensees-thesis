# Size480 coordination tests

Run `python -m pytest -q tests/test_size480_cages.py`. Exercises include the tension trigger across states, stale force rejection, curved paths, lane placement, lap exclusions, starter reserve and GUI command. The [method](../components/nbc105/size480_cages.py.md) documents the separate private seven-layout run and its limitations.

Two tests cover ten bars on a side in pairs and the third bar in the corners of a column.
