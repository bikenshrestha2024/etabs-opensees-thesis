# literature_parameter_sets.py

Typed, opt-in accessors over the verified register so every read paper's data has a code consumer.

- `family(prefix)`: all register values under a prefix, canonical units.
- `cao2024_brb_calibration()`, `guerrero2025_brb_steel02()`, `korkmaz2026_fvd_catalog()`, `lin2018_example()`, `smith2007_example()`, `saxena2022_device_parameters()`.

Nothing here changes the building model, its defaults or its cards; a caller must opt in. Solver use of these values is comparison or benchmark data, not engineering acceptance.
Tests: `tests/test_literature_parameter_sets_20261203.py` (every register family reachable; Cao K = Fy/dy within 1-2 %; Guerrero Py = K uy; Lin example reproduces Table 4 UM periods within 2 %).

Register status: `LITERATURE/Components/VERIFIED_SOURCE_VALUES.csv` now reports `RUNTIME_CONSUMED` for keys observed read by production modules (`tools/build_register_consumer_map.py` writes `REGISTER_RUNTIME_CONSUMERS.json`), `MATCH`, `BY_CONSTRUCTION` or `DIFFERS_DOCUMENTED`. The Kolozvari 2018 RW-A15-P10-S78 geometry and f'c are cross-checked against `definitions.WALL_REFERENCE_PROFILE`; the differences are the paper's rounding of inch values to SI.
