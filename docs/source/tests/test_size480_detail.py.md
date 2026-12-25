# Size480 regression checks

Run `python -m pytest -q tests/test_size480_detail.py`. The tests cover the first elastic singularity, signed column effects, cage area and link geometry, the independent 4% and 6% limits, beam clearance, changed effective depth and moment strength, the GUI command, and saved mesh identity. See [calculation basis](../components/nbc105/size480_detail.py.md). Full private model inputs are required for a seven-layout run.
