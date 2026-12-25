# Ribbed brace progress at 14:00 on 25 December 2026

This is separate from the retained **Common480_SHS350x20** design. Both trial tubes have 350 × 350 × 16 mm walls and four 14 mm ribs. The 100 mm and 90 mm rib widths identify different studies. Use the read-only monitor described in the [main report](README.md) for later updates.

## 100 × 14 mm ribs

The M1, M3 and M5 linear workers stopped before a complete design stage. Their saved status still indicated running. For each of these layouts, 33 ULS combinations were available for a separate member replay. The presence of saved combinations does not imply completion of all modal, drift and recorder stages. The other four layouts had no completed design at inspection.

| Layout | Model prefix | Stage count at exit | Braces | Governing brace | Push kN | Buckling kN | Peak use |
|---|---|---:|---:|---:|---:|---:|---:|
| M1 | 40e095e0fca8 | 7/14 | 20 | 1236 | 7530.36 | 7658.20 | 0.98331 |
| M3 | 7ef877206b56 | 6/14 | 56 | 1232 | 6443.42 | 7658.20 | 0.84138 |
| M5 | e1a22338e233 | 6/14 | 112 | 1232 | 6183.02 | 7658.20 | 0.80737 |

The archived trial runtime uses the study assumption α = 0.34 for ribbed compression members. Verify fabrication, weld details, buckling curve selection, connections, section classification and effective length independently. No change was made to the main section defaults. The M1 result supersedes the preliminary screening ratio 1.012 obtained using forces from a different tube. M1 ULS MRSM reported X 0.520% and Y 0.702%. No SLS or nonlinear acceptance is implied.

For reproduction use the corresponding 100 × 14 study parent as the argument in a separate Python process from this revision. The temporary constant applies only to this isolated replay. The design uses the stored forces and omits the independent frame option. The quoted ratios are brace checks, independent of any adjacent member sensitivity.

```python
import sys
from pathlib import Path
from components.ui.opensees_studio_case import load_case
from components.nbc105 import reinforcement_design as d

for layout in ("M1", "M3", "M5"):
    case = load_case(Path(sys.argv[1]).resolve() / layout)
    f = d.design_folders(case.root, case.model_sha256)
    assert len(f) == 33 and all("ULS" in key for key in f)
    sections = {v["properties"]["section"] for v in case.payload["frames"] if v["category"] == "BRACE"}
    assert sections == {"350*350*16 SHS ribs 100*14"}
    d.BRACE_ALPHA = .34
    result, *_ = d.design(case.payload, case.model_sha256, f)
    print(layout, case.model_sha256, result["summary"]["braces"])
```

## 90 × 14 mm ribs and building test

All seven layouts were built. The linear batch was active and the M1 Northridge XY building test controller was waiting. No matching building-test summary was available for either rib width. Individual brace replays driven by older model extension histories and a proposed peak-window run cannot establish full-duration nonlinear performance.
