# P28 static recorders and parity checks

[Recorder](../../../../components/nbc105/p28_recorders.py) · [Tests](../../../../tests/test_p28_recorders.py) · [Standalone analysis](../model/portable_linear.py.md) · [Response validation](p25_review.py.md)

Use the project Conda interpreter from the repository root.

```powershell
$batch = "../outputs/Common480_SHS350x16_R90x14_P28/OpenSees_Python/20261226_105000_396531/BeamChecks_P28"
python -m components.nbc105.p28_recorders "$batch" --audit-only
```

Omit `--audit-only` to generate missing captures. The builder runs at most two standalone OpenSeesPy processes at once, with sequential MKL and single-threaded OpenMP and OpenBLAS. For manual use of the internal `--layout M0` worker, first set `MKL_THREADING_LAYER=SEQUENTIAL` and `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`. A completed capture is reused. An interrupted or inconsistent capture stops the builder for investigation.

The worker checks the model, configuration and script against the seven pinned exports. It adds observers in memory to the exported `_esm` routine immediately after each scheduled `_static` solve and the ULS gravity solve. It also calls the exported `_gravity` for full service gravity and the two seismic preloads. The primary files stay unchanged. No response spectra or time histories are rerun.

## Coverage per layout

| Static state | Snapshots |
|---|---:|
| Gravity benchmark, D + L | 1 |
| Strength gravity, 1.2D + 1.5L | 1 |
| ULS and SLS seismic preloads | 2 |
| ULS ESM comparison and stability | 16 |
| SLS ESM | 8 |
| IS 16700:2023 §7.2(d) initial P–Δ, 1.2D + 0.5L ± 1.5E | 8 |

Each `recorders/M#/…_domain.npz` contains signed static responses for the full applied state including gravity. Each node has a displacement vector in metres and radians. Each element has one global action vector per end, ordered Fx, Fy, Fz in kN and Mx, My, Mz in kN·m. Use the node and element tags with the export's `M#_Nodes.csv` and `M#_Elements.csv` maps. Multiple elements can represent one physical member.

```python
import numpy as np

def read_static(path, node, element):
    with np.load(path, allow_pickle=False) as block:
        i, = np.flatnonzero(block["nodes"] == node)
        j, = np.flatnonzero(block["tags"] == element)
        sizes = block["sizes"]
        start = sizes[:j].sum()
        actions = block["global_end_forces"][start:start + sizes[j]]
        return block["displacements"][i], actions.reshape(-1, 6)
```

The primary `M#/*_elements.npz` files contain 12 MRSM element envelopes, covering two limit states, two axes and three eccentricities. Their CQC magnitudes lack simultaneous signs and individual nodal displacement histories. Local member checks require the appropriate local transformation or shell section cut and load combination. These recorders provide no nonlinear damper acceptance.

## Audit files

- `recorders/M#/Capture.json` identifies the exact model, configuration, script, solver and file hashes. The worker checks all response arrays against the source tag lists and rejects duplicates, missing components and nonfinite values.
- `recorders/Families.csv` lists elements and component counts by family, type and connectivity. Each explicit coupling beam uses a Timoshenko beam element. The 3,400 RC wall panels per layout have one 28 mm steel panel each with matching nodes and source IDs. The two materials have distinct tags. Their shared motion assumes perfect bond and supplies no connector or buckling verification.
- `recorders/Parity.csv` checks all 36 cases against the 32 physical support tags and the expected vertical load within 0.05 kN. For 34 cases it also compares all six signed reaction components with the primary run, using 1e-6 absolute tolerance in kN or kN·m and 1e-9 relative tolerance. The primary calculation subtracts the two preload vectors internally, so their individual reaction components have no saved reference. Both storey response CSVs must match byte for byte.
- `recorders/Coverage.csv` gives counts, peak absolute differences and capture hashes by layout. Agreement confirms replay consistency. Member strength, stability, connection details and record-based performance require separate checks.
