"""Reassemble Trial F from seven Preview50 exports in a private, elastic-only tree.

[REF tools/preview50_sizing/README.md] [REF docs/validation/20261229_TAPER28/README.md]
"""

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[2]
REP = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_32"
LIB = ROOT / "docs/validation/20261229_TAPER28/Study28/Preview50/Build"
SCHEDULE = "8da904197645ae37077e0fbf62a2423974e19665e0655e5b10662f949a4ec6cf"
PARENT_CS = "cb6f1e750d4eba52b45c945dc0532c365e2d9c2236e0cf375a2c89aa78a706fa"
LAYOUTS = tuple(f"M{i}" for i in range(7))


def _sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _read(path):
    return json.loads(path.read_bytes())


def _rows(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _schedule():
    if _sha(REP / "TrialF.csv") != SCHEDULE:
        raise ValueError("Changed Trial F schedule")
    rows = _rows(REP / "TrialF.csv")
    assert len({(r["beam"], r["zone"]) for r in rows}) == len(rows) == 184
    zones = defaultdict(dict)
    for r in rows:
        zones[r["beam"]][r["zone"]] = (float(r["b_mm"]), float(r["h_mm"]))
    assert len(zones) == 66
    big = sorted(k for k, v in zones.items() if (1250, 1250) in v.values())
    assert len(big) == 56
    assert all(
        v == dict.fromkeys(["START", "MIDDLE", "END"], (1250, 1250))
        for k, v in zones.items()
        if k in big
    )
    return zones, big


def _engine_text(text, big):
    checks = [
        ('CURRENT_STUDY = "Preview50"', 'CURRENT_STUDY = "TrialF"'),
        (
            "for w in range(650, min(d, 1100) + 1, 50)},",
            'for w in range(650, min(d, 1100) + 1, 50)} | {"Beam 1250*1250": 1.5625},',
        ),
        (
            "d not in (1050, 1150)",
            "d not in ((1250,) if key in TRIAL_SPANS else (1050, 1150))",
        ),
        (
            "value not in range(650, 1101, 50)",
            "value not in ((1250,) if key in TRIAL_SPANS else range(650, 1101, 50))",
        ),
        (
            "def _depths(cfg, widths):",
            f"TRIAL_SPANS = frozenset({big!r})\n\ndef _depths(cfg, widths):",
        ),
        (
            "len(widths) != 750",
            "len(widths) != 750 or not TRIAL_SPANS.issubset(widths)",
        ),
        (
            "Expected 750 physical beam widths from 650 to 1100 mm in 50 mm steps",
            "Expected 56 specific 1250 mm beams and 694 ordinary scheduled beams",
        ),
    ]
    for old, new in checks:
        if text.count(old) != 1:
            raise ValueError(old)
        text = text.replace(old, new)
    return text


def _prepare(src, root):
    rel = Path("components/model/common_sections.py")
    engine = root / "Engine"
    source = src / "Engine"
    if _sha(source / rel) != PARENT_CS:
        raise ValueError("Unknown Preview50 common sections")
    text = _engine_text((source / rel).read_text("utf8"), _schedule()[1])
    if not engine.exists():
        shutil.copytree(
            source,
            engine,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"),
        )
        (engine / rel).write_text(text, encoding="utf8", newline="\n")
    assert (engine / rel).read_text("utf8") == text
    for path in source.rglob("*.py"):
        key = path.relative_to(source)
        if key != rel:
            assert _sha(engine / key) == _sha(path), key
    return engine


def _apply(cfg, name, parent):
    zones, big = _schedule()
    scope = cfg["member_scope"]
    assert scope["study"] == "Preview50" and scope["layout"] == name
    assert cfg["storey_heights_mm"] == [
        3800 if k in (13, 25) else 4000 for k in range(1, 26)
    ]
    assert cfg["roof_trial"]["reinforcement_trial_MPa"] == 550
    assert cfg["core_trial"]["chs_basis"] == "CHS_IS800_PIN_V1"
    assert cfg["core_trial"]["plate_schedule_mm"] == [55, 55, 50, 45, 40] + [36] * 20
    mapped = [r for r in _rows(REP / "RevitMapping.csv") if r["layout"] == name]
    assert len(mapped) == len(zones) and {r["beam"] for r in mapped} == set(zones)
    for r in mapped:
        k = r["beam"]
        assert set(zones[k].values()) == {(float(r["b_mm"]), float(r["h_mm"]))}
        assert (cfg["beam_widths_mm"][k], cfg["beam_depths_mm"][k]) == (
            float(r["old_b_mm"]),
            float(r["old_h_mm"]),
        )
        assert (k in big) == (r["geometry_changed"] == "1")
        if k in big:
            cfg["beam_widths_mm"][k] = cfg["beam_depths_mm"][k] = 1250
            cfg["frame_property_overrides"][k] = {
                "assigned_section": "Beam 1250*1250",
                "width_m": 1.25,
                "depth_m": 1.25,
            }
        else:
            assert (r["old_b_mm"], r["old_h_mm"]) == (r["b_mm"], r["h_mm"])
    scope.update(study="TrialF", parent=parent, trial_sha256=SCHEDULE)
    cfg["roof_trial"]["scope"] = (
        "Trial F elastic export. D + L includes roof. Frame cages require separate nonlinear assignment."
    )
    return big


def _pairs(model, proposed):
    nodes = model["nodes"]
    legs = defaultdict(list)
    for r in proposed:
        legs["FVD", r["node_j"]].append(r["node_i"])
    for f in model["frames"]:
        if f["category"] == "BRACE" and f["properties"].get("round_m") == [
            0.4064,
            0.02,
        ]:
            assert f["properties"]["E"] == 200000000
            lo, hi = sorted(f["nodes"], key=lambda n: nodes[str(n)][2])
            legs["CHS", hi].append(lo)
    for (kind, apex), (i, j) in legs.items():
        a, b, c = [nodes[str(n)] for n in (i, j, apex)]
        assert (
            math.isclose(math.dist(a, b), 6)
            and math.isclose(a[2], b[2])
            and math.isclose(c[2] - a[2], 3.8)
        )
        assert all(math.isclose((a[k] + b[k]) / 2, c[k], abs_tol=1e-6) for k in (0, 1))
        spans = [
            s for s in model["frames"] if s["category"] == "BEAM" and apex in s["nodes"]
        ]
        assert len(spans) == 2 and len({s["object"] for s in spans}) == 1
        assert all(
            s["physical_width_m"] == s["physical_depth_m"] == 1.25 for s in spans
        )
        yield {
            "kind": kind,
            "lower_i": i,
            "lower_j": j,
            "apex": apex,
            "top_z": c[2],
            "bay_m": 6.0,
            "rise_m": 3.8,
            "leg_m": math.dist(a, c),
        }


def _build(src, root, name):
    import generate as g
    import gravity

    from components.inputs.output_contract import atomic_json

    L = g.L
    ref = _read(src / "Build" / f"Built{name}.json")
    parent = src / "Cases" / name
    dest = root / "Cases" / name
    build = root / "Build"
    oldsha = _sha(parent / L.MODEL)
    assert oldsha == ref["model_sha256"] and _sha(parent / L.CONFIG) == ref["config"]
    cfg = _read(parent / L.CONFIG)
    big = _apply(cfg, name, oldsha)
    g.CS._widths(cfg)
    dest.mkdir(parents=True, exist_ok=False)
    for fn in (L.METADATA, L.ASSIGNMENTS, L.MATERIALS, L.TOPOLOGY, L.LOADS):
        if (parent / fn).is_file():
            shutil.copyfile(parent / fn, dest / fn)
    atomic_json(dest / L.CONFIG, cfg)
    _, report = g.prepare_complete_export(dest)
    if not report.get("elastic_assembled"):
        raise ValueError(str(report.get("assembly_errors"))[:750])
    new = _read(dest / L.MODEL)
    old = _read(parent / L.MODEL)
    mi = _sha(dest / L.MODEL)
    assert new["config_sha256"] == _sha(dest / L.CONFIG) and mi != oldsha
    assert g.geometry_sha256(new) == g.geometry_sha256(old)
    for k in ("nodes", "supports", "diaphragms", "shells"):
        assert new[k] == old[k], k
    changed = Counter()
    for x, y in zip(old["frames"], new["frames"], strict=True):
        if y["category"] == "BEAM" and str(y["object"]) in big:
            assert (
                y["physical_width_m"] == y["physical_depth_m"] == 1.25
                and y["properties"]["A"] > x["properties"]["A"]
            )
            assert y["properties"]["E"] == x["properties"]["E"]
            changed[str(y["object"])] += 1
        else:
            assert x == y, (x["object"], y["object"])
    assert sorted(changed) == big
    for k in old["unfactored_patterns"]:
        if k != "Self Weight":
            assert new["unfactored_patterns"][k] == old["unfactored_patterns"][k], k
    receipt = _read(parent / L.RECEIPT)
    receipt.update(model_sha256=mi, trial_parent=oldsha)
    atomic_json(dest / L.RECEIPT, receipt)
    site = g.study_site_values(parent)
    (dest / g.FOLDER).mkdir(exist_ok=True, parents=True)
    atomic_json(dest / g.FOLDER / g.SITE, site)
    proposed = g.verifydevices(parent, dest, oldsha, new, cfg, mi)
    if proposed:
        path = g.dh.review_path(dest, mi)
        review = _read(path)
        review["scope"] = (
            "Trial F numerical comparison only. Replace host diagonals. No parallel elastic brace."
        )
        atomic_json(path, review)
    pairs = [dict(layout=name, **pair) for pair in _pairs(new, proposed)]
    assert len(pairs) == ref["pairs"] and len(proposed) == ref["FVD"]
    if pairs:
        g.save(build / f"Pairs{name}.csv", pairs)
    assert Counter(a[0] for a in g.wp.of_piers(new, mi).values()) == {
        55.0: 18,
        50.0: 9,
        45.0: 9,
        40.0: 9,
        36.0: 180,
    }
    r = gravity.inspect(g.load_case(dest))
    dw = r["dead_kN"] - ref["dead_kN"]
    assert (
        dw > 0
        and abs(dw - new["total_downward_load_kN"] + old["total_downward_load_kN"])
        < 1.0e-5
    )
    assert abs(dw - r["active_Table5_kN"] + ref["active_Table5_kN"]) < 1.0e-5
    g.save(build / f"Source{name}.csv", [r])
    result = dict(
        **r,
        net_change_kN=dw,
        config=_sha(dest / L.CONFIG),
        parent=oldsha,
        CHS=ref["CHS"],
        FVD=ref["FVD"],
        pairs=len(pairs),
        trial_sha256=SCHEDULE,
        changed_beams=len(changed),
        changed_segments=sum(changed.values()),
        geometry=g.geometry_sha256(new),
        status="ASSEMBLED_ONLY",
    )
    atomic_json(build / f"Built{name}.json", result)
    print(name, mi, dw, len(pairs), flush=True)


def _main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("layouts", nargs="+", choices=LAYOUTS)
    parser.add_argument("--outputs", type=Path, default=ROOT.parent / "outputs")
    args = parser.parse_args()
    if os.name == "nt":
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    for key in (
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[key] = "1"
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    src = args.outputs.resolve() / "Study28/Preview50"
    root = args.outputs.resolve() / "Study33/TrialF"
    assert root.resolve() == root and not root.is_symlink()
    (root / "Build").mkdir(exist_ok=True, parents=True)
    engine = _prepare(src, root)
    os.chdir(engine)
    sys.path[:0] = [str(engine), str(LIB)]
    for name in args.layouts:
        if (
            psutil.virtual_memory().available < 2.1 * 2**30
            or shutil.disk_usage(root).free < 12 * 2**30
        ):
            raise MemoryError("Leave room for the seven workers")
        _build(src, root, name)


if __name__ == "__main__":
    _main()
