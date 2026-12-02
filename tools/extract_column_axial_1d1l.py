"""Extract per-column axial forces from a 1.0 D + 1.0 L gravity solve of a rebuilt export.

[REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md] full gravity = 100 % DL + 100 % LL
(GRAVITY_1.0D_1.0L); NBC 105:2025 Table 5-1 seismic weight is a different case and is not used here.
[REF components/model/assembly.py build_complete_model, apply_gravity_profile]

Usage (needs a rebuilt export folder, which is not stored in the repository):
  python tools/extract_column_axial_1d1l.py EXPORT_FOLDER OUT.json

Output records the applied total, support count and per-column compression P (kN, positive = compression,
max of N_i and -N_j), with section name and gross area. The result is only as good as the export: a
rebuild with default assembler policies differs from the user's VERIFIED_CLEAR_BEAM run. This is not native
acceptance and not an ETABS comparison.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__)
        return 2
    folder, out = Path(argv[0]).resolve(), Path(argv[1])
    os.environ["OPENSEES_GRAVITY_PROFILE"] = "GRAVITY_1.0D_1.0L"
    from tools.run_nltha_headless import install_tk_stub_if_missing
    install_tk_stub_if_missing()
    sys.path.insert(0, str(folder / "OpenSees_Runtime_V118"))
    import openseespy.opensees as ops
    from OpenSees_Complete_Export_V118 import build_complete_model
    report = build_complete_model(folder, mode="elastic", preload=True, limit_state="ULS")
    data = json.loads((folder / "OpenSees_Complete_Model_Data_V118.json").read_text(encoding="utf-8-sig"))
    rows = []
    for tag, frame in enumerate(data["frames"], 100001):
        if frame.get("category") != "COLUMN":
            continue
        force = list(ops.eleResponse(tag, "localForce"))
        if len(force) != 12:
            continue
        props = frame["properties"]
        rows.append({"object": frame["object"], "section": props["section"], "area_m2": props["A"],
                     "P_compression_kN": max(force[0], -force[6])})
    out.write_text(json.dumps({"profile": "GRAVITY_1.0D_1.0L", "total_downward_load_kN": data.get("total_downward_load_kN"),
                               "columns": rows}, indent=1), encoding="utf-8")
    print(f"columns={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
