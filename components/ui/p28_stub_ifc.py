"""Exterior beam extension trial for coordination. [REF docs/source/components/ui/p28_stub_ifc.py.md]"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from components.nbc105.p28_linear import require, rows, save
from components.nbc105.size480_cages import source_hook
from components.shared.file_hashing import sha256_file
from components.ui import r90_plated_ifc as plated
from components.ui import r90_revit as rev


def ends(payload):
    """Identify one-sided beam incidences directly from the pinned frame connectivity. [REF docs/source/components/ui/p28_stub_ifc.py.md]"""
    columns = defaultdict(set)
    sides = defaultdict(list)
    xyz = {int(k): np.asarray(v, dtype=float) for k, v in payload["nodes"].items()}
    for f in payload["frames"]:
        if f["category"] == "COLUMN":
            for n in f["nodes"]:
                columns[n].add((f["physical_width_m"], f["physical_depth_m"]))
        elif f["category"] == "BEAM":
            require(
                (f["physical_width_m"], f["physical_depth_m"]) == (0.48, 1.0),
                "beam section",
            )
            i, j = f["nodes"]
            v = xyz[j] - xyz[i]
            a = int(np.abs(v).argmax())
            require(
                a < 2 and np.count_nonzero(np.abs(v) > 1.0e-7) == 1, "beam orientation"
            )
            for n, sign, zone in ((i, -1, "START"), (j, 1, "END")):
                sides[n, a].append((str(f["object"]), zone, sign * int(np.sign(v[a]))))
    result = {}
    for (n, a), links in sides.items():
        if n not in columns:
            continue
        require(
            len(columns[n]) == 1 and len({q[2] for q in links}) == len(links),
            "ambiguous joint",
        )
        if len(links) == 1:
            beam, zone, sign = links[0]
            require((beam, zone) not in result, "ambiguous beam end")
            width, depth = next(iter(columns[n]))
            require(width == depth and width in (1.10, 1.25), "column section")
            result[beam, zone] = (n, tuple(xyz[n]), a, sign, width)
    return result


def stub(exterior, r):
    """Read the extension length in mm, recheck the saved projection, return metre bounds. [REF docs/source/components/ui/p28_stub_ifc.py.md]"""
    n, location, a, sign, width = exterior[r["beam"], r["zone"]]
    hook = source_hook(width * 1000, json.loads(r["top"]), json.loads(r["bottom"]))
    length = int(r["stub_mm"])
    z = location[2]
    level = round(z / 3.8)
    require(
        r["status"] == "STUB STUDY ONLY"
        and hook["projection_ok"]
        and hook["extension_mm"] == length
        and abs(hook["min_margin_mm"] - float(r["projection_mm"])) < 1.0e-6
        and abs(float(r["z_m"]) - z) < 1.0e-6
        and 1 <= level <= 25
        and abs(level * 3.8 - z) < 1.0e-6,
        "reserve hook mismatch",
    )
    centre = np.array(location, dtype=float)
    centre[2] -= 0.5
    centre[a] += sign * (width + length / 1000) / 2
    dims = np.array([0.48, 0.48, 1.0])
    dims[a] = length / 1000
    return {
        "beam": r["beam"],
        "zone": r["zone"],
        "node": n,
        "level": level,
        "direction": ("+" if sign > 0 else "-") + "XY"[a],
        "column_mm": int(1000 * width),
        "stub_mm": length,
        "margin_mm": hook["min_margin_mm"],
        "gross_kN": hook["extra_D_kN"],
        "bounds": np.round([centre - dims / 2, centre + dims / 2], 8).tolist(),
    }


def build(root, out):
    """Verify identical topology in seven layouts and write one IFC plus a placement ledger. [REF docs/source/components/ui/p28_stub_ifc.py.md]"""
    root, out = Path(root).resolve(), Path(out)
    source = out.parent / "Beam" / "Reserve_Beams.csv"
    digest = sha256_file(source)
    schedule = rows(source)
    planned = [r for r in schedule if r["status"] or r["stub_mm"]]
    require(
        len(schedule) == len({(r["beam"], r["zone"]) for r in schedule}) == 1750
        and len(planned) == 550,
        "beam schedule",
    )
    layouts = []
    common = None
    for name in plated.PINS:
        case = rev.load_case(root / name)
        require(plated._matches(case), "P28 fingerprints")
        exterior = ends(case.payload)
        require(
            exterior.keys() == {(r["beam"], r["zone"]) for r in planned},
            "termination mismatch",
        )
        if common is None:
            common = exterior
        require(exterior == common, "different end placement")
        layouts.append(
            {
                "layout": name,
                "model_sha256": case.model_sha256,
                "schedule_sha256": digest,
                "ends": len(exterior),
                "release": "COORDINATION ONLY",
            }
        )
    require(common and sha256_file(source) == digest, "schedule changed")
    locations = [stub(common, r) for r in planned]
    require(
        Counter(r["level"] for r in locations) == {i: 22 for i in range(1, 26)},
        "level mismatch",
    )
    boxes = np.array([r["bounds"] for r in locations])
    model = rev.Ifc("P28_Stub_Trial")
    ledger = []
    for i, r in enumerate(locations):
        lo, hi = boxes[i]
        overlap = np.minimum(hi, boxes[:i, 1]) - np.maximum(lo, boxes[:i, 0])
        require(not (overlap > 1.0e-7).all(axis=1).any(), "intersecting stub envelopes")
        key = f"TRIAL-F{r['beam']}-{r['zone']}"
        solid = rev.box((lo + hi) / 2, hi - lo)
        part = rev.Part(
            "STUD", key, r["level"], "Beam extension envelope only", (solid,)
        )
        gid = model.add(part)
        ledger.append(
            {
                "tag": key,
                "global_id": gid,
                **{k: v for k, v in r.items() if k != "bounds"},
                **{
                    f"{axis}_{end}_m": point[j]
                    for j, axis in enumerate("xyz")
                    for end, point in (("min", lo), ("max", hi))
                },
                "release": "COORDINATION ONLY",
            }
        )
    # Reuse only the shared orange proxy style. Set the IFC ObjectType explicitly.
    text = (
        model.finish()
        .replace("R90_P28_Stub_Trial_P25.ifc", "Stub_trials.ifc")
        .replace(",'STUD',", ",'TRIAL_BEAM_EXTENSION',")
    )
    require(
        len({r["global_id"] for r in ledger})
        == text.count("IFCBUILDINGELEMENTPROXY(")
        == text.count(",'TRIAL_BEAM_EXTENSION',")
        == 550
        and set(re.findall(r"#\d+", text)) == set(re.findall(r"#\d+(?==)", text)),
        "invalid IFC",
    )
    for info in layouts:
        info["gross_kN"] = round(sum(r["gross_kN"] for r in locations), 6)
    out.mkdir(parents=True, exist_ok=True)
    (out / "Stub_trials.ifc").write_text(text, encoding="ascii")
    save(out / "Locations.csv", ledger)
    save(out / "Summary.csv", layouts)
    return layouts


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    folder = cli.parse_args().root.resolve()
    build(
        folder, rev.reports_root(folder / "M0") / rev.TOGETHER / "P28_detail" / "Stubs"
    )
