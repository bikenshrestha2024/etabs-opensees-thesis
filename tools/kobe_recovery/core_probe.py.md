# Registered motions on an isolated 25-storey core

[Driver](core_probe.py) · [Inputs](sequence_inputs.py.md) · [Other local tests](sequence_probe.py.md) · [Checks](assembly_scan.py.md)

From One_Metre with the [research runtime](wall_runtime.py.md) and pinned trial paths, run the following in PowerShell. Each case requires a fresh destination.

```powershell
python @runtime core_probe --direct $direct --worker-repo $env:KOBE_WORKER_REPO --out Joint_Review/Consistency/Core (0..15)
```

Each XY or YX case rebuilds the same 4,250 layered walls and all 100 openings. The 37 lowest wall nodes are clamped for this diagnostic. The tower uses 32 physical supports with a separate transfer assembly. The local model keeps only the source nodal masses and the local gravity convention with 30% live load, omitting floor panels, perimeter frames, diaphragm constraints, braces and dampers. These choices isolate wall and opening reassembly. They cannot establish building response, code compliance or the effect of previous cycles.

After five gravity increments, the model starts from rest for four record increments around the largest horizontal acceleration magnitude. This preserves both signed components and their native time increment. Each case checks the actual applied factors, clock, dual convergence, unchanged layer stress and coupling response, and all 5,025 free nodes. The diagnostic gates of 0.0001 kN and 0.001 kN·m are numerical checks chosen for this experiment. The tests use the M45 cube basis and assumed 36 MPa unconfined cylinder equivalent.

All 16 cases passed at gravity and the four dynamic stations. Across these 80 observations, 9,520,000 point and layer comparisons showed no stress change. See the [report](stress_review.py.md) for step coverage. Gorkha provenance remains open. Loma Prieta uses the shorter common duration.
