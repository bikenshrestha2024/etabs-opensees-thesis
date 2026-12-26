"""Signed static balance, spectral checks and isolated P28 trial reports.
[REF docs/validation/P28_MOVE.md]
"""

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import numpy as np

from components.nbc105 import p28_detail_report as detail
from components.nbc105 import p28_force_alignment as alignment
from components.nbc105 import p28_move as mv
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file
from components.ui.opensees_studio_case import load_case


def reaction(path, expected, supports=None):
    """Check all 32 support identities and three force totals. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    a = np.loadtxt(path, delimiter=",")
    require(
        a.shape == (32, 7) and np.isfinite(a).all() and len(set(a[:, 0])) == 32,
        "invalid supports",
    )
    if supports is not None:
        require(set(a[:, 0]) == supports, "foundation tags")
    error = max(abs(a[:, 1:4].sum(axis=0) - np.array(expected)))
    require(error <= 0.05, "reactions off balance")
    return error


def audit_mass(script, spec, report, reference, log):
    """Inspect both mass tables and the actual preload. Never infer mass from D+L. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    data = report["inputs"]
    orig = reference["inputs"]
    delta = np.asarray(spec["storey_kN"])
    require(
        delta.shape == (25,)
        and np.allclose(delta + orig["weights"], data["weights"], rtol=0, atol=1e-6)
        and np.allclose(
            data["aw"], [2.0731745152354573, 2.2030803324099724], rtol=0, atol=1e-10
        ),
        "mass or area mismatch",
    )
    require(
        abs(data["fullWeight"] - orig["fullWeight"] - sum(delta)) < 1e-5
        and abs(data["fullWeight"] - report["gravity_kN"]) <= 0.05,
        "full load changed",
    )
    source = script.read_text(encoding="utf-8-sig").split("ops.mass(*row)")
    require(len(source) == 3, "mass block count")
    for part in source[:2]:
        mass = json.loads(
            part[part.rindex("'''[", 0, part.rindex("'''")) + 3 : part.rindex("'''")]
        )
        ids = {str(row[0]) for row in mass}
        require(len(mass) == len(ids) and spec["delta"].keys() <= ids, "mass tags")
        for axis in (1, 2, 3):
            total = sum(
                row[axis] * 9.81 - spec["delta"].get(str(row[0]), (0.0, 0.0, 0.0))[2]
                for row in mass
            )
            # Vertical entries also carry the fixed base weights. Horizontal entries exclude them.
            target = (
                sum(data["weights"])
                if axis < 3
                else data["fullWeight"] - 0.7 * data["liveWeight"]
            )
            require(abs(total - target) < 0.001, "seismic mass")
    measured = {}
    for line in log.read_text(encoding="utf8", errors="replace").splitlines():
        if line.startswith("gravity "):
            _, key, load, reac = line.split()
            target = data["fullWeight"] - (
                0 if key == "gravity" else 0.7 * data["liveWeight"]
            )
            require(
                abs(float(load) - target) < 0.05
                and abs(float(reac) - target) < 0.05
                and key not in measured,
                "measured gravity",
            )
            measured[key] = float(reac)
    require(set(measured) == {"gravity", "uls", "sls"}, "gravity traces")
    return measured


def verify(root, run, name, levels):
    """Reconstruct the layout signature and verify gravity, P–Δ and response scaling. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    folder = run / name
    files = mv.receipt(folder)
    spec = json.loads((folder / "Trial.json").read_bytes())
    direct = root / "OpenSees_Python" / mv.SOURCE
    baseline = json.loads(
        (direct / "BeamChecks_P28" / name / "complete.json").read_bytes()
    )
    report = json.loads((folder / "complete.json").read_bytes())
    expected = mv.plan(root, name, levels)
    expected.update(
        reference_model=baseline["model_sha256"],
        reference_full_kN=baseline["inputs"]["fullWeight"],
        reference_seismic_kN=sum(baseline["inputs"]["weights"]),
    )
    sha = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
    require(
        json.loads(json.dumps(expected)) == spec
        and report["model_sha256"] == sha
        and report["layout"] == name
        and report["stage"] == "all",
        "trial identity",
    )
    return _verify_outputs(
        direct, run, name, levels, spec, report, baseline, sha, files
    )


def _verify_outputs(direct, run, name, levels, spec, report, baseline, sha, files):
    folder = run / name
    meas = audit_mass(
        direct / (name + ".py"), spec, report, baseline, run / (name + ".log")
    )
    inputs = report["inputs"]
    gravity = inputs["fullWeight"]
    live = inputs["liveWeight"]
    supports = set(np.loadtxt(folder / "gravity_supports.csv", delimiter=",")[:, 0])
    errors = [reaction(folder / "gravity_supports.csv", [0, 0, gravity])]
    d, l = inputs["strengthGravity"]
    errors.append(
        reaction(
            folder / "ULS_gravity_supports.csv",
            [0, 0, d * (gravity - live) + l * live],
            supports,
        )
    )
    initial = []
    spectra = []
    for state, n in (("uls", 24), ("sls", 8)):
        current = report[state]
        table = rows(folder / (state + "_static.csv"))
        config = inputs["schedule"][state]
        require(
            len(table) == 25 * n and len({item[0] for item in config}) == n,
            "static count",
        )
        for case, axis, factor, ecc, d, l in config:
            arr = [r for r in table if r["case"] == case]
            require(
                [int(r["storey"]) for r in arr] == list(range(1, 26))
                and all(
                    (
                        r["axis"],
                        float(r["E"]),
                        int(r["ecc"]),
                        float(r["D"]),
                        float(r["L"]),
                    )
                    == (axis, factor, ecc, d, l)
                    for r in arr
                ),
                "incomplete combination",
            )
            base = factor * current["reference"][axis]["esm_kN"]
            require(abs(float(arr[0]["V_kN"]) - base) < 0.01, "base shear")
            error = reaction(
                folder / (case + "_supports.csv"),
                [
                    -base if axis == "X" else 0,
                    -base if axis == "Y" else 0,
                    d * (gravity - live) + l * live,
                ],
                supports,
            )
            errors.append(error)
            if case.startswith("IS_INITIAL"):
                require((d, l, abs(factor)) == (1.2, 0.5, 1.5), "IS combination")
                peak = max(arr, key=lambda r: float(r["pdelta"]))
                initial.append(
                    {
                        "layout": name,
                        "case": case,
                        "D": d,
                        "L": l,
                        "E": factor,
                        "ecc": ecc,
                        "storey": peak["storey"],
                        "first": float(peak["first"]),
                        "second": float(peak["pdelta"]),
                        "amplification_at_peak": float(peak["ratio"]),
                        "max_ratio": max(float(x["ratio"]) for x in arr),
                        "error_kN": error,
                    }
                )
        modes = np.loadtxt(folder / (state + "_modes.csv"), delimiter=",")
        require(
            modes.shape == (40, 5)
            and np.isfinite(modes).all()
            and min(modes[:, 0]) > 1 / 33,
            "modal set",
        )
        for axis in "XY":
            ref = current["reference"][axis]
            for ecc in ("E0", "Eminus", "Eplus"):
                key = axis + "_" + ecc
                m = current["mrsm"][key]
                scale = max(1.0, ref["esm_kN"] / m["raw_kN"])
                status = m["drift"] <= current["limit"]
                require(
                    m["raw_kN"] > 0
                    and math.isclose(m["scale"], scale)
                    and math.isclose(m["scaled_kN"], scale * m["raw_kN"])
                    and m["displacement_factor"] == 1
                    and 90 <= m["mass_pct"] <= 100.001
                    and abs(sum(modes[:, 3 + "XY".index(axis)]) - m["mass_pct"]) < 1e-5,
                    "spectrum scaling",
                )
                curve = np.loadtxt(
                    folder / (state + "_" + key + "_stories.csv"), delimiter=","
                )
                require(
                    curve.shape == (25, 5)
                    and np.isfinite(curve).all()
                    and math.isclose(np.max(abs(curve[:, 3:])), m["drift"]),
                    "spectrum stories",
                )
                spectra.append(
                    dict(
                        layout=name,
                        state=state.upper(),
                        axis=axis,
                        ecc=ecc,
                        **ref,
                        **m,
                        limit=current["limit"],
                        drift_check="OK" if status else "OVER",
                        esm_drift=current["peak"]["ESM_" + axis],
                        old_mrsm=baseline[state]["mrsm"][key]["drift"]
                        if state in baseline
                        else "",
                    )
                )
    require(len(initial) == 8, "initial P-delta coverage")
    info = {
        "layout": name,
        "steel": spec["steel"],
        "dampers": spec["dampers"],
        "levels": " ".join(map(str, levels)),
        "deeper": len(spec["beams"]),
        "supports": len(supports),
        "gravity_kN": meas["gravity"],
        "preload_kN": meas["uls"],
        "seismic_kN": sum(inputs["weights"]),
        "beam_added_kN": spec["added_kN"]["BEAM"],
        "leg_added_kN": spec["added_kN"].get("BRACE", 0.0),
        "stub_added_kN": spec["added_kN"]["STUB"],
        "max_balance_kN": max(errors),
        "initial_ratio": max(x["max_ratio"] for x in initial),
        "min_mass_pct": min(x["mass_pct"] for x in spectra),
        "static": sum(k.endswith("_domain.npz") for k in files),
        "modal": sum(k.endswith("_elements.npz") for k in files),
        "trial": sha,
        "reference": spec["model"],
        "manifest": sha256_file(folder / "Verified.json"),
        "preload_basis": "Measured vertical reactions, ULS and SLS",
        "release": "OPEN",
    }
    for state in ("uls", "sls"):
        info[state + "_esm_pct"] = 100 * max(
            report[state]["peak"]["ESM_" + ax] for ax in "XY"
        )
        info[state + "_mrsm_pct"] = 100 * max(
            z["drift"] for z in report[state]["mrsm"].values()
        )
        info[state + "_old_mrsm_pct"] = (
            100 * max(z["drift"] for z in baseline[state]["mrsm"].values())
            if state in baseline
            else ""
        )
    return info, initial, spectra


def cuts(root, run, name):
    """Recover the steel shear peak and matching concrete at each pier. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    from components.nbc105 import p28_joint_audit as audit

    base = root / "REPORTS/ALL_LAYOUTS"
    panels = rows(base / "P28_linear/Connectors/Panels.csv")
    transfer = {
        (r["pattern"], r["scenario"]): r
        for r in rows(base / "P28_joint/Transfer/Transfer.csv")
    }
    ids = audit.panel_indices(
        root / "OpenSees_Python" / mv.SOURCE / "BeamChecks_P28", name, panels
    )
    yield from audit.recover(run / name, ids, panels, transfer, "Move", name)


REQUIRED = {
    "index.html",
    "As_of.txt",
    "Layouts.csv",
    "Spectrum.csv",
    "Initial.csv",
    "Plate.csv",
    "Members/Summary.csv",
    "Beams/Positions.csv",
    "Members/CHS_options.csv",
    "Collectors/K220_research_sample.ifc",
    "Beams/Hook_option.ifc",
    "Beams/Hook_loads.csv",
    "Collectors/Anchorage.csv",
    "Collectors/Summary.csv",
    "Collectors/Free_ends.csv",
    "R84/Runs.csv",
    "R84/Linear.csv",
    "R84/Linear_members.csv",
    "R84/Layouts.csv",
    "R84/Elastic.csv",
    "R84/FVD.csv",
    "R84/Channels.csv",
    "R84/Brace_basis.csv",
    "R84/Materials.csv",
    "R84/Bars.csv",
    "R84/Hoop_limits.csv",
    "R84/Common_checks.csv",
    "R84/Matched.csv",
    "R84/Sampled.csv",
    "Beams/Mapping.csv",
    "Beams/Pins.csv",
    "Beams/Selected.ifc",
    "Beams/Schedules.csv",
    "Beams/Index.csv",
}


def validate(out):
    """Reject mixed layouts or incomplete evidence before publication. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    info = rows(out / "Layouts.csv")
    require(
        [r["layout"] for r in info] == list(NAMES)
        and len({r["levels"] for r in info}) == 1,
        "layouts or beam mismatch",
    )
    levels = list(map(int, info[0]["levels"].split()))
    pins = rows(out / "Beams/Pins.csv")
    require(
        len(pins) == len({(r["layout"], r["brace"]) for r in pins}) == 296
        and len(rows(out / "Beams/Mapping.csv")) == 125,
        "geometry",
    )
    require(
        set(levels) == {int(r["level"]) for r in rows(out / "Beams/Selected.csv")},
        "selected floors",
    )
    for f in rows(out / "Beams/Index.csv"):
        require(
            Path(f["file"]).name == f["file"]
            and sha256_file(out / "Beams" / f["file"]) == f["sha256"],
            "IFC mismatch",
        )
    member = rows(out / "Members/Summary.csv")
    frequencies = {"Initial": 8, "Plate": 450, "Spectrum": 12}
    for stem, n in frequencies.items():
        data = rows(out / (stem + ".csv"))
        require(
            len(data) == 7 * n
            and all(sum(r["layout"] == k for r in data) == n for k in NAMES),
            "missing " + stem,
        )
    for r in info:
        name = r["layout"]
        require(
            sum(p["layout"] == name for p in pins) == int(r["steel"])
            and int(r["deeper"]) == 5 * len(levels),
            "assignment",
        )
        found = [p for p in member if p["layout"] == name]
        require(
            len(found) == 7
            and all(
                p["model"] == r["trial"] and p["levels"] == r["levels"] for p in found
            ),
            "member results changed",
        )
    require(len(rows(out / "Collectors/Anchorage.csv")) == 200, "diagonal cages")


def assemble(root, run, out, levels):
    """Write the cross-layout balance and response tables. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    summaries = []
    initial = []
    all_m = []
    plates = []
    # A conditional linear projection. This does not alter the perfect-bond FE model.
    locations = {
        r["panel"].removeprefix("P28-"): r
        for r in rows(out / "Collectors/Locations.csv")
        if r["trial"] == "K220"
    }
    require(len(locations) == 225, "collector mapping")
    for name in NAMES:
        print("Balance and plate cuts", name, flush=True)
        info, second, response = verify(root, run, name, levels)
        summaries.append(info)
        initial.extend(second)
        all_m.extend(response)
        for r in cuts(root, run, name):
            p = locations[r["member"]]
            share = abs(r["steel_kN"]) / float(p["upper_kN"])
            plates.append(
                {
                    **r,
                    "K220_pattern": p["pattern"],
                    "upper_kN": p["upper_kN"],
                    "share_of_target": share,
                    "K220_screen_key_kN": share * float(p["peak_kN"]),
                    "K220_screen_edge_kN_mm": share * float(p["edge_kN_mm"]),
                }
            )
    for label, values in (
        ("Layouts", summaries),
        ("Initial", initial),
        ("Spectrum", all_m),
        ("Plate", plates),
    ):
        save(out / (label + ".csv"), values)


def anchor_option(out):
    """Coordinate the post-solve hook extensions separately from the analysed model. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    from components.model.p28_transfer_beams import _layer

    data = rows(out / "Beams/Mapping.csv")
    schedule = None
    for name in NAMES:
        transfer = rows(out / "Members" / name / "Transfer.csv")
        subset = {
            r["beam"]: (
                int(r["run_stub_mm"]),
                max(int(r["trial_stub_mm"]), int(r["run_stub_mm"])),
                float(r["unmodelled_stub_kN"]),
            )
            for r in transfer
            if r["run_stub_mm"]
        }
        require(
            len(subset) * 3 == len(transfer)
            and (schedule is None or schedule == subset),
            "different exterior amendments",
        )
        schedule = subset
    shifts = []
    selected = []
    for p in data:
        if p["beam"] not in schedule:
            continue
        old, new, extra = schedule[p["beam"]]
        require(
            old == int(p["stub_mm"])
            and math.isclose(extra, (new - old) * 0.0144, abs_tol=1e-8),
            "extension load",
        )
        row = {k: float(v) for k, v in p.items() if k.endswith(("_m", "_mm"))}
        selected.append(
            {
                **row,
                "level": int(p["level"]),
                "outward": p["outward"],
                "beam": p["beam"],
                "stub_mm": new,
            }
        )
        dy = 1 if p["outward"] == "+Y" else -1
        shifts.append(
            {
                "layout": "M0-M6",
                "level": p["level"],
                "beam": p["beam"],
                "end": p["outward"],
                "joint": p["node_i" if dy == -1 else "node_j"],
                "old_mm": old,
                "proposed_mm": new,
                "additional_kN": extra,
                "additional_Mx_kNm": -dy
                * extra
                * (row["column_mm"] + new + old)
                / 2000,
                "scope": "POST-SOLVE ONLY",
            }
        )
    require(len(shifts) == len(schedule), "missing beam")
    save(out / "Beams/Hook_loads.csv", shifts)
    save(out / "Beams/Hook_option.csv", _layer(out / "Beams", "Hook_option", selected))


def alternatives(out):
    """Map physical spans, with the cap held fixed. Never claim braces were relocated. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    from components.model.outrigger_layout import CAP_STOREY, STOREYS

    tracks = rows(out / "Beams/Mapping.csv")
    records = []
    for storey in STOREYS:
        for r in tracks:
            if int(r["level"]) in (storey, CAP_STOREY):
                records.append(
                    {
                        "transfer_floor": storey,
                        "cap": CAP_STOREY,
                        "role": "cap" if int(r["level"]) == CAP_STOREY else "transfer",
                        "beam": r["beam"],
                        "x_m": r["x_m"],
                        "low_y_m": r["y_low_m"],
                        "high_y_m": r["y_high_m"],
                        "top_m": r["top_m"],
                        "node_i": r["node_i"],
                        "node_j": r["node_j"],
                        "status": "PLAN ONLY - REBUILD BRACE AND DEVICE ENDPOINTS",
                    }
                )
        require(
            len({x["beam"] for x in records if x["transfer_floor"] == storey}) == 10,
            "missing moving floor track",
        )
    save(out / "Beams/Positions.csv", records)


def seal(out, source):
    """Validate the offline report and bind it to the source detailing review. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    validate(out)
    anchor_option(out)
    alternatives(out)
    (out / "As_of.txt").write_text(
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), encoding="utf8"
    )
    dashboard(out)
    files = {
        p.relative_to(out).as_posix(): sha256_file(p)
        for p in sorted(out.rglob("*"))
        if p.suffix in {".csv", ".html", ".ifc", ".txt"}
    }
    require(REQUIRED <= files.keys(), "incomplete study")
    temp = out / "Evidence.tmp"
    temp.write_text(
        json.dumps(
            {"detail": sha256_file(source / "Evidence.json"), "files": files}, indent=2
        ),
        encoding="utf8",
    )
    temp.replace(out / "Evidence.json")


def page(case):
    """Locate the newest verified report matching a selected study layout. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    try:
        source = detail.page(case)
        if not source:
            return None
        evidence = max(
            source.parent.parent.glob("P28_Move*/Evidence.json"),
            key=lambda p: p.stat().st_mtime_ns,
        )
        data = json.loads(evidence.read_bytes())
        require(
            data["detail"] == sha256_file(source.with_name("Evidence.json"))
            and REQUIRED <= data["files"].keys(),
            "stale P28 report",
        )
        for k, digest in data["files"].items():
            path = (evidence.parent / k).resolve()
            require(
                path.is_relative_to(evidence.parent.resolve())
                and sha256_file(path) == digest,
                "modified " + k,
            )
        return evidence.with_name("index.html")
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, AttributeError):
        return None


def execute(root, levels=mv.DEFAULT, stop=None, workers=2):
    """Use the completed P28 sources. Publish only after all seven receipts and checks. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    import shutil

    from components.model import p28_transfer_beams
    from components.nbc105 import p28_collector_trial, p28_move_members, p28_r84_review
    from components.shared.disk_space import compress

    root = root.resolve()
    source = detail.page(load_case(root / "M0"))
    require(
        source and source.parent.name == "P28_detail",
        "open the pinned P28 detail report first",
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    batch = root.parent / "P28_Move" / stamp
    out = source.parent.parent / ("P28_Move_" + stamp)
    run = batch / "Run"
    print("Beam storeys", *levels, "· P28 axes unchanged", flush=True)
    require(
        shutil.disk_usage(root).free > 1850 * 1024**2,
        "Allow at least 1850 MiB for the recorder archive",
    )
    mv.run(root, run, levels, workers, stop)
    if stop and stop.exists():
        return
    for label, f in [
        (
            "Beam assignments",
            lambda: p28_transfer_beams.build(root, out / "Beams", levels),
        ),
        (
            "Connector alternatives",
            lambda: p28_collector_trial.build(root, out / "Collectors"),
        ),
        ("Member screens", lambda: p28_move_members.build(root, run, out / "Members")),
        ("Balance", lambda: assemble(root, run, out, levels)),
        ("Claude windows", lambda: p28_r84_review.build(root, batch / "R84")),
    ]:
        if stop and stop.exists():
            return
        print(label, flush=True)
        f()
    shutil.copytree(batch / "R84", out / "R84")
    from components.nbc105 import p28_material_card

    p28_material_card.build(
        root.with_name("Common480_SHS350x16_R84x15_P28"), out / "R84"
    )
    alignment.build(root, out)
    seal(out, source.parent)
    compress(out)
    print(out / "index.html", flush=True)


def dashboard(out, private=True):
    """Render the offline study from the exported tables. [REF docs/source/components/nbc105/p28_move_report.py.md]"""
    info = rows(out / "Layouts.csv")
    loads = rows(out / "Spectrum.csv")
    members = rows(out / "Members/Summary.csv")
    elastic = alignment.matched(out / "R84")
    fixed = rows(out / "R84/Common_checks.csv")
    worst = max(elastic, key=lambda r: float(r["single_peak"]))
    forces = rows(out / "R84/Channels.csv")
    bracing = rows(out / "R84/Brace_basis.csv")
    histories = rows(out / "R84/Runs.csv")
    comparisons = rows(out / "R84/Matched.csv")
    r84 = [r for r in histories if r["study"] == "R84"]
    steel = [
        r
        for r in rows(out / "Collectors/Summary.csv")
        if r["key"] == "K220" and float(r["fc_MPa"]) == 25 and float(r["bow_mm"]) == 2
    ]
    edges = [r for r in rows(out / "Collectors/Free_ends.csv") if r["key"] == "K220"]
    data = rows(out / "Plate.csv")
    schedules = rows(out / "Beams/Schedules.csv")
    asof = escape((out / "As_of.txt").read_text(encoding="utf8"))

    def maximum(group, k):
        return max(float(r[k]) for r in group)

    def f(value, digits=3):
        return format(float(value), f",.{digits}f") if value != "" else "—"

    def table(header, records):
        def cells(values, tag):
            return (
                "<tr>"
                + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)
                + "</tr>"
            )

        return (
            '<div class="scroll"><table><thead>'
            + cells(header.split("|"), "th")
            + "</thead><tbody>"
            + "".join(cells(r, "td") for r in records)
            + "</tbody></table></div>"
        )

    def links(*paths):
        return (
            "<nav>"
            + "".join(
                f'<a href="{escape(path)}">{escape(label)}</a>'
                for path, label in paths
                if (out / path).is_file()
            )
            + "</nav>"
        )

    def by_stage(stage):
        return (p for p in members if p["stage"] == stage)

    drift = table(
        "Layout|CHS / FVD|D + L · kN|Seismic · kN|Initial ×|ESM ULS %|MRSM ULS %|ESM SLS %|MRSM SLS %",
        (
            [
                r["layout"],
                r["steel"] + " / " + r["dampers"],
                f(r["gravity_kN"], 1),
                f(r["seismic_kN"], 1),
                f(r["initial_ratio"]),
            ]
            + [f(r[k + "_pct"]) for k in ("uls_esm", "uls_mrsm", "sls_esm", "sls_mrsm")]
            for r in info
        ),
    )
    modal = table(
        "Layout|State|Axis|Ecc.|ESM kN|Raw kN|Scale|Scaled kN|Mass %|Peak level|Drift %",
        (
            [
                r["layout"],
                r["state"],
                r["axis"],
                r["ecc"],
                f(r["esm_kN"], 1),
                f(r["raw_kN"], 1),
                f(r["scale"], 5),
                f(r["scaled_kN"], 1),
                f(r["mass_pct"], 2),
                r["storey"],
                f(100 * float(r["drift"])),
            ]
            for r in loads
        ),
    )
    damage = table(
        "Layout|Stage|First zones over|First N–M–T|First V–T|Revised over|Revised peak|IS flags|IS peak|AISC flags|AISC peak",
        (
            [
                r["layout"],
                r["stage"],
                r["beam_flags"],
                f(r["NMT_peak"]),
                f(r["VT_peak"]),
                r["proposal_flags"],
                f(r["proposal_peak"]),
                r["IS_flags"],
                f(r["IS_peak"]),
                r["AISC_flags"],
                f(r["AISC_peak"]),
            ]
            for stage in ("ESM_ULS", "MRSM_ULS_bound")
            for r in by_stage(stage)
        ),
    )
    reference_note = ""
    if (out / "R84/Linear_members.csv").exists():
        entries = rows(out / "R84/Linear_members.csv")
        verify_count = {
            m: sum(int(r["entries"]) for r in entries if r["method"] == m)
            for m in ("ESM", "MRSM")
        }
        n_flags = sum(int(r["flagged"]) for r in entries)
        reference_note = f"<p>The independent R84 reference uses 480 × 1000 beams. Its saved review shows {n_flags:,} flags across {verify_count['ESM']:,} ESM entries and {verify_count['MRSM']:,} MRSM entries. These counts exclude nonlinear acceptance, the separate connector study and the CHS trial.</p>"
    sampled = {
        r["run"]: r for r in rows(out / "R84/Sampled.csv") if r["study"] == "R84"
    }
    cover_file = out / "R84/Whole_face.csv"
    if cover_file.exists():
        for rec in rows(cover_file):
            sampled[rec["run"]]["whole_face_use"] = rec["use"]
    actual = table(
        "Layout|Motion|Axis|State|Status|Last s|Target s|Sample s|Free face|Rib only|Whole face|Whole pier",
        (
            [
                p.get(k, "")
                for k in ("layout", "event", "orientation", "state", "status")
            ]
            + [f(p.get(k, "")) for k in ("through_s", "target_s")]
            + [
                f(sampled.get(p["run"], {}).get(k, ""))
                for k in (
                    "through_s",
                    "shortening_unrestrained",
                    "shortening_restrained",
                    "whole_face_use",
                    "whole_use",
                )
            ]
            for p in r84
        ),
    )
    compared = table(
        "Motion|Ref.|Common s|Changed segments|Free face|Rib only|Whole pier|Plate share",
        (
            [p["event"], p["reference"], f(p["through_s"]), p["beam_segments_changed"]]
            + [
                f(p.get("R84_" + k, ""))
                for k in (
                    "shortening_unrestrained",
                    "shortening_restrained",
                    "whole_use",
                    "steel_share_use",
                )
            ]
            for p in comparisons
        ),
    )
    detail_links = links(
        *[
            (p.relative_to(out).as_posix(), p.parent.name + " · " + p.stem)
            for p in sorted((out / "Members").rglob("*.csv"))
            if p.name != "Summary.csv"
        ]
    )
    ifc = (
        links(
            *[
                (p.relative_to(out).as_posix(), p.stem + " · IFC")
                for p in sorted(out.rglob("*.ifc"))
            ]
        )
        if private
        else "<p>IFC files are local. Open the matching P28 study in the GUI to link the coordination layers.</p>"
    )
    member_links = links(
        *[
            (p.relative_to(out).as_posix(), p.stem)
            for p in sorted((out / "Members").glob("*.csv"))
        ]
    )
    level = escape(info[0]["levels"].replace(" ", ", "))
    html = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>P28 | Section trials and movable beam schedule</title>
    <style>
    *{box-sizing:border-box}body{margin:0;background:#eff4f7;color:#17334a;font:16px/1.53 'Segoe UI',sans-serif}main{max-width:1240px;margin:auto;padding:2.5vw}header,section{margin:0 0 16px;padding:clamp(16px,3vw,32px);background:white;border-radius:14px}header{background:#10314d;color:white}h1{font-size:clamp(25px,3vw,36px);line-height:1.2}small{font-weight:600;color:#8adfdb;letter-spacing:.08em}h2{margin:0;color:#12435b;font-size:22px}h3{font-size:17px}p{max-width:94ch}nav{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 0}a{font-size:14px;font-weight:600;color:#035b63;background:#e4f5f2;text-decoration:none;padding:7px 11px;border-radius:5px}a:hover,a:focus{text-decoration:underline}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:14px}td,th{white-space:nowrap;text-align:right;padding:8px 11px;border-bottom:1px solid #dce5ea}tr:nth-child(even){background:#f3f7f8}th{background:#e5edf3;position:sticky;top:0}th:first-child,td:first-child{text-align:left;font-weight:600}summary{cursor:pointer;font-weight:600;color:#11646f}details{margin-top:18px}.scroll{max-height:480px;overflow:auto;margin:14px 0}.flag{border-left:4px solid #e59837;padding:10px 14px;background:#fff3dc;color:#763f00}.metrics{display:flex;gap:22px;flex-wrap:wrap}.metrics b{display:block;font-size:24px;color:#a3ede5}</style>"""
    html += f"""<main><header><small>DIRECT OPENSEESPY &nbsp; / &nbsp; P28 &nbsp; / &nbsp; {asof}</small>
    <h1>CHS 323.9 × 35 and deeper transfer beams</h1>
    <p>Common trial at storeys {level}. Explicit coupling beams, 28 mm plates and fixed openings. The saved R84 histories are a separate study.</p>
    <div class="metrics"><div><b>{len(info)} layouts</b>32 foundations each</div><div><b>{info[0]["deeper"]} beams</b>480 × 1200 mm per layout</div><div><b>{f(maximum(info, "uls_mrsm_pct"))}% / {f(maximum(info, "sls_mrsm_pct"))}%</b>Peak MRSM drift · ULS / SLS</div></div></header>
    <section><h2>Building response</h2><p class="flag">Research trial. A drift check does not establish strength, anchorage, buckling restraint or composite action.</p>{drift}
    <p>Initial × is the highest storey amplification in eight signed IS 16700 §7.2(d) cases. NBC 105 ULS ESM is a comparison. MRSM scales force responses, with the drift scale held at one. The minimum modal mass is {f(min(float(r["min_mass_pct"]) for r in info), 2)}%. The largest static balance error is {maximum(info, "max_balance_kN"):.3g} kN.</p>
    <details><summary>Inspect both axes and all eccentricities</summary>{modal}</details>
    {links(("Layouts.csv", "Weights and drift"), ("Initial.csv", "Initial P–Δ"), ("Spectrum.csv", "Base shear scaling"))}</section>
    <section><h2>If the outrigger moves</h2><p>Five physical spans per level follow grid coordinates. Select the new transfer level and cap for a design trial, or freeze the full sweep in every layout to compare positions at the same stiffness schedule. Only the selected beam schedule has been solved here.</p>
    {table("Option|Floors|Deeper beams|Extensions", ([p[k] for k in ("option", "levels", "beams", "extensions")] for p in schedules))}
    <p>Changing the beam schedule keeps the pin axes in place. Relocating the actual braces or dampers needs a new connected model, load and mass audit and seven new analyses. The 550 proposed exterior extensions are load allowances. Their local stiffness and anchorage remain open.</p>
    {links(("Beams/Positions.csv", "Eleven transfer positions"), ("Beams/Mapping.csv", "All 125 spans"), ("Beams/Selected.csv", "Trial beams"), ("Beams/Pins.csv", "CHS pin axes"), ("Beams/Schedules.csv", "Storey options"))}</section>
    <section><h2>Strength screens</h2><p>ESM uses signed static end forces. MRSM lists a preload plus component bound. Independent component peaks do not define a simultaneous signed design combination. IS curve c and AISC axial checks are separate from the NBC assessment. No rib restraint is credited to CHS.</p>
    <p>Revised values use a common bar proposal in the deeper beams. The largest separate sway shear proxy is {f(maximum(members, "transfer_sway_proxy"), 4)}. Check the roof, joints, torsion, bar development and actual capacity shear before adoption. Thickness options use fixed forces from the 35 mm run.</p>
    <p class="flag">The alternate bars need {info[0]["deeper"]} exterior hook checks per layout. The initial P–Δ combinations also exceed the separate capacity screens. The additional weight beyond the analysis is {f(maximum(members, "stub_extra_kN"), 2)} kN per tower. Link Hook_option instead of Selected for the proposed projections.</p>
    {links(("Beams/Hook_loads.csv", "Post-solve hook loads"), ("Beams/Hook_option.csv", "Revised envelopes"))}
    {damage}{member_links}<details><summary>Inspect member records by layout</summary>{detail_links}</details></section>
    <section><h2>Plate transfer and diagonal anchorage</h2>
    <p>For the fresh ESM cuts, the largest absolute steel share is {f(100 * maximum(data, "share_of_target"), 1)}% of its upper transfer target. The model assumes perfect bond. The table retains the concurrent concrete force and a conditional projection to the connector test.</p>
    <p>Separate K220 sensitivity at 25 MPa and 2 mm bow. The four-edge fixture reaches {f(maximum(steel, "additive_pressure_index"))} on the combined pressure screen. The free-edge peak reaches {f(maximum(edges, "shear_kN"), 1)} kN per key. Neither fixture proves actual edge restraint. Key weight alone adds {f(maximum(steel, "net_kN"), 0)} kN and is excluded from the global runs.</p>
    <p>Under the reference P28 demands, the revised cage layout reduces narrow outer gaps from {steel[0]["old_outer_under25"]} to {steel[0]["new_outer_under25"]}. Bar spacing and projected fit do not verify confined force transfer. The short end-pier geometry exception remains.</p>
    {links(("Plate.csv", "New signed ESM cuts"), ("Collectors/Summary.csv", "Key alternatives"), ("Collectors/Free_ends.csv", "Unrestrained ends"), ("Collectors/Receiver.csv", "Receiving steel"), ("Collectors/Anchorage.csv", "Diagonal cages"), ("Collectors/Locations.csv", "Masks and clearances"), ("Collectors/Mesh.csv", "Coupon mesh"))}</section>
    <section><h2>R84 · Same member, same design?</h2>
    <p>{sum(int(r["cuts"]) for r in forces):,} signed or component extrema checked against the contributing recorder files. {sum(int(r["over_1e_9"]) for r in forces):,} differences above 10⁻⁹. Of {len(bracing)} axial brace ratios, {sum(abs(float(r["difference"])) > 1e-9 for r in bracing)} differ. These compare the recorded linear cases only. Check local axes, end, face offset, preload and sign before comparing methods.</p>
    {links(("R84/Channels.csv", "Six action channels"), ("R84/Brace_basis.csv", "Brace capacities and lengths"), ("R84/Materials.csv", "Core and cover properties"), ("R84/Bars.csv", "Bar examples"), ("R84/FVD.csv", "Reduced FVD study"))}
    <p>One common RC schedule · {sum(int(r["checked"]) for r in fixed):,} member and zone checks across gravity and signed-pair envelopes. {sum(int(r["checked"]) - int(r["passed"]) for r in fixed)} flagged. Peak {f(maximum(fixed, "highest_use"), 8)}. Excludes separate sensitivities, slab detailing, connections and nonlinear acceptance.</p>
    {links(("R84/Common_checks.csv", "Fixed reinforcement · 25 cases per layout"), ("R84/Separate_flags.csv", "Annex B and IS · common envelope"))}
    <p>Above braces, compare hoop demand using the largest of analysis shear, sway shear and brace pull. Older nonlinear reports omitted pull when inferring effective depth. The elastic checks already included it. Keep the simultaneous shear and torsion check separate.</p>
    {links(("R84/Hoop_limits.csv", "Affected beam zones · previous and corrected strengths"))}
    <p>Matching design hashes · LTHA · XY · 5% · eight pairs. Highest average use {f(maximum(elastic, "peak_use"), 6)}. Highest individual use {f(worst["single_peak"], 6)} at {escape(worst["layout"])} · {escape(worst["single_member"])} · {escape(worst["single_record"])}. The elastic check excludes damper forces. The archive includes earlier bar schedules. Match the design hash in Materials before using an entry.</p>
    {links(("R84/Elastic.csv", "LTHA by design revision"))}</section>
    <section><h2>Claude’s 84 × 15 mm rib study</h2>{reference_note}<p>Read-only snapshot. Last recorded times and completion receipts are distinct. Different beam schedules confound the rib comparison. No CHS history was run here. Whole face uses the current post-buckling check. Free face and rib only are sensitivities. Whole pier refers to the wall.</p>{links(("R84/Whole_face.csv", "Current brace check · plastic shortening"))}{actual}
    <details><summary>Compare common durations and restraint assumptions</summary>{compared}</details>
    {links(("R84/Linear.csv", "R84 drift and spectra"), ("R84/Linear_members.csv", "R84 force checks"), ("R84/Runs.csv", "All attempts"), ("R84/Matched.csv", "Common windows"), ("R84/Layouts.csv", "Layout identity"), ("R84/Sampled.csv", "Observed responses"))}</section>
    <section><h2>Revit coordination</h2><p>Link one beam option and the corresponding CHS layout. These overlays occupy the same axes as the source members. Review replacements separately. The connector example is a local trial only.</p>{ifc}</section></main></html>"""
    (out / "index.html").write_text(html, encoding="utf8", newline="\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--levels", type=int, nargs="+", default=mv.DEFAULT)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--stop", type=Path)
    args = p.parse_args()
    execute(args.root, mv._levels(args.levels), args.stop, args.workers)
