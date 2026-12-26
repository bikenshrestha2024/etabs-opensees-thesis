# P25 standalone OpenSees Tcl

[Exporter](../../../../components/nbc105/p25_tcl.py) · [Python study](../../../../components/nbc105/p25.py) · [Native runtime](../../../../components/model/portable_linear.tcl) · [Tests](../../../../tests/test_p25_tcl.py)

## Export and recheck

Run from the repository using the project Conda environment. Set `$root` to the R90 study containing M0–M6 and the verified `OpenSees_Python` export. Each destination layout must already have the matching P25 Python file and `Plate.json`.

```powershell
$root = "../outputs/Common480_SHS350x16_R90x14"
$run = Join-Path $root "REPORTS/ALL_LAYOUTS/P25_run3"
python -m components.nbc105.p25_tcl $root $run --check
```

Omit `--check` to generate **new** sibling files. Append a layout name such as `M6` to restrict the operation. Existing scripts are protected by exclusive creation. In a launcher, call `components.nbc105.p25_tcl.generate(case, out)` immediately after `p25.generate(case, out)`. Both receive the run parent. The returned path points to the standalone Tcl file. Check mode compares source text in memory and never starts a solver.

## Native use

OpenSees Tcl clears the active domain. Use a fresh process. In an interactive Tcl session, set `linearOnly` to 1 and `modelCase` to `gravity`, `uls` or `sls` before sourcing the layout for a linear build. Unset `linearOnly` retains any device links included by the original export in the preview. The analysis path builds the elastic system for gravity, static cases and response spectrum. It does not activate time histories.

```tcl
set linearOnly 1
set modelCase uls
source M6.tcl
puts [llength [getEleTags]]
```

To solve, run `OpenSees.exe M6.tcl --run all` in the layout folder, or use `gravity`, `uls` or `sls` in place of `all`. Use the same Tcl libraries and native dependencies as the Studio launcher. When spawning from Python on Windows, pass `stdin=subprocess.DEVNULL` to avoid an invalid inherited input handle. Each analysis creates a fresh timestamped results directory. Check its `complete.txt` before reading results.

## Data and limitations

The generator checks the model and configuration hashes, original Python and Tcl script hashes, recalculated plate plan and paired mass, load and area values. The parent Tcl export supplies the equations, load schedule, P-Delta procedures, spectrum, modal checks and CQC. This translation does not revise the seismic code interpretation or certify design.

- The elastic wall model uses two equivalent concrete skins and an embedded 25 mm steel plate sharing nodes. The concrete section follows the same membrane and bending moment equivalence in `p25.py`. Both sections have zero density. Gravity loads and nodal masses carry the net weight change exactly once.
- An opening-edge split replaces 200 provisional shell faces per profile. Matching the final tag and all four ordered node IDs prevents a second plate at these faces. Explicit coupling beams and slabs retain their original definitions.
- Both full gravity and vertical preload gain 4,197.404945 kN. The storey seismic ledger gains 4,145.970491 kN after excluding restrained base mass. Plate connectivity assumes perfect interaction. It cannot establish connector, buckling, anchorage or nonlinear performance.

## Read the recorded data

Each static case, gravity and preload receives a `*_domain.bin` file of native doubles. First read six global displacement and rotation components per node in `*_nodes.csv` order. The remaining signed global end forces follow `*_elements.csv`, whose second column gives the width of each element vector. Support reactions retain separate CSV files. Units are kN, m, s and radians.

The MRSM files retain the original modal force recorder and scale. The `*_nodal_modes.bin` file uses signed modal nodal responses in mode-major order, with nodes ordered as in the corresponding preload index. Each `*_displacements.bin` file applies directional participation and the displacement multiplier through CQC, independently of the base-shear force multiplier. Component envelopes need not occur together.

## Build evidence

P25_run3 was exercised with native OpenSees 3.8.0 (04ed155c) by invoking each generated structure and load procedure in a temporary verification harness, without analysis. All 21 builds had 11,672 nodes, 3,400 plates sharing final wall connectivity, and equal X and Y masses. Maximum absolute discrepancies against the Tcl ledger were below 0.000001 kN for vertical loads and horizontal seismic weight. In each ULS build, a zero-state recorder sample had unique element IDs and a byte count consistent with the recorded widths.

| Linear domain | M0 | M1 | M2 | M3 | M4 | M5 | M6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Elements | 19,850 | 19,870 | 19,850 | 19,906 | 19,886 | 19,962 | 19,922 |
| Full gravity kN | 311,284.85 | 311,481.73 | 311,617.22 | 311,836.13 | 311,971.62 | 312,387.40 | 312,658.38 |
| Seismic weight kN | 275,905.21 | 276,102.10 | 276,237.59 | 276,456.49 | 276,591.98 | 277,007.77 | 277,278.75 |

The native build check does not demonstrate agreement of solved ESM, MRSM, drift or reinforcement demands. Those require independent analysis and comparison.

The [plate sensitivity and H6 workflow](../../../validation/P25_H6.md) reconstructs the requested variant before checking the companion Tcl script.
