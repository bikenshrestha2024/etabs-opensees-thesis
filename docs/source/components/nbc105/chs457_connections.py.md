# CHS457 connection replay

[Calculation](../../../../components/nbc105/chs457_connections.py) · [Engineering assumptions, citations and interpretation](../../../validation/CHS457_CONNECTIONS.md) · [Fixture tests](../../tests/test_chs457_connections.py.md)

Run from the repository root in the project Conda environment. The child process isolates its OpenSeesPy domain from the GUI.

```powershell
$env:MKL_THREADING_LAYER="SEQUENTIAL"
$env:MKL_NUM_THREADS="1"
$env:OPENBLAS_NUM_THREADS="1"
python -m components.nbc105.chs457_connections "../outputs/Common480_SHS350x16_R84x15_P28" "../outputs/CHS457/Connections" --chs "../outputs/CHS457/Forces/Braces.csv"
```

The Python API is `build(root, out, chs=None)`. The reference input is the R84 root. The reader checks pinned hashes of its 20261226_131729_614288 linear-review files and the three 20261226_114843 damper design files. If CHS forces are unavailable omit the optional input. CHS rows then explicitly show missing building evidence. A supplied CSV must cover all 296 matching layout, brace and tag keys once, with nonnegative C and T magnitudes in kN for ESM_ULS, MRSM_ULS and IS_INITIAL. The producer is responsible for case provenance. The digest in Summary.csv identifies the imported force file.

- **Sections.csv** distinguishes the gross NBC target, expected-strength AISC sensitivity and weld diagnostics.
- **Forces.csv** resolves each leg magnitude into horizontal and vertical components. **Summary.csv** retains method-level peaks. **Supports.csv** checks separate idealized seat loads at the capacity targets.
- **Fixture.csv** reports 16 isolated axial and reaction checks in OpenSeesPy. The unit-area trusses use axial rigidity EA and K times length in kN, lengths in metres and pin-ended work points. Prescribed apex forces follow the two supplied leg actions.
- **Forks.csv** reports pin and lug indices, with dual-path sensitivity for braces. **Device_ends.csv** replays reduced-study FVD data, without history or manufacturer qualification.
- **Wall_actions.csv** reports peak saved R84 pier proxies by method and width. **Wall_paths.csv** distinguishes gross material quantities and the zero replacement credit for corner angles.

Every status remains OPEN. No global model, recorder, motion, reinforcement or device history is modified.
