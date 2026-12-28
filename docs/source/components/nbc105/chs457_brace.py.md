# CHS457 brace and support review

[Source](../../../../components/nbc105/chs457_brace.py) · [Limits and evidence](../../../validation/CHS457_BRACE.md) · [Tests](../../tests/test_chs457_brace.py.md)

Run from the repository root in the project Conda environment with the existing linear study available.

```powershell
$env:MKL_THREADING_LAYER = "SEQUENTIAL"
$env:OPENBLAS_NUM_THREADS = "1"
python -B -m components.nbc105.chs457_brace ../outputs/CHS457 ../outputs/CHS457/Brace
```

The public call `build(study, out)` reads `Forces/Layouts.csv`, `Forces/Braces.csv` and `Connections/Summary.csv` and returns seven summary dictionaries. To reproduce from the public tables, substitute `REPORTS/STUDIES/CHS457` for the first argument and select a separate output folder. The reader verifies the connection receipt, tag and member uniqueness, layout counts, full-length strength ratios and three matched connection action peaks per active layout. The published LF file can reproduce the original CRLF digest by restoring the record separators. Every data byte must still match. The summary identifies the digest of the file actually read.

| Output | Coverage |
| --- | --- |
| Summary.csv | M0–M6. Unprefixed columns are the nominal-wall full-length curve-b indices. Each `_over` count is for that layout and action. Empty utilization denotes no steel. |
| Legs.csv | One row per steel leg with compression and tension magnitudes for seven actions, product-specific fixed-demand indices and separate LRFD checks. |
| Sections.csv | Two product assumptions, wall and member slenderness, axial capacities, expected forces and plastic deformation limits before connection adjustments. |
| Transition.csv | Three sharing ratios for the tube and the thickened shoulder. Common pin and lug diagnostics appear on both parts. |
| Collector.csv | Four paired load assumptions at two sharing ratios on the local steel collar. These are unit-detail sensitivities shared across layouts. |

`section`, `transition` and `collector` use MPa, mm, kN and kN m. They read no dynamic records and make no changes to tower geometry, stiffness, mass, material definitions or the active history runs. The connection target is common to all active layouts. Changes to steel grade, pin geometry or work points require new calculations.
