"""Single-storey Direct wall cuts. Run the CLI in a fresh, one-thread process.

[REF m6_wall_audit.py.md]
[REF m6_wall_law_calibration.py.md]
[REF components/nonlinear_time_history/core_wall_history.py _define_layered_wall]
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import statistics
from collections import Counter
from pathlib import Path
from time import perf_counter

from . import m6_wall_audit as wa
from .m6_wall_audit import close, require
from .m6_wall_law_calibration import fit
from .m6_wall_law_trial import LAW

BASE = 330_000_000
VARIANTS = ("direct", "matched", "fsam", "fitted", "split")
GRAVITY = "d13530d1d1e7c1a07cf204a323e8aba3868c13f51275773db382ee8bd0566034"
MOTION = "5138abe4c0e202a21eee9fadaab0e850b46da2756483fe3beacc137c784199f4"
CUTS = (("407", 24, 18676), ("426", 5, 18787), ("556", 2, 19514))


def native():
    for name in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[name] = "1"
    import openseespy.opensees as ops

    return ops


def load_inputs(direct, worker_repo):
    """Validate both archive identities before decoding structural geometry."""
    direct, worker_repo = Path(direct).resolve(), Path(worker_repo).resolve()
    audit = wa.audit(direct, worker_repo)
    local = Path(__file__).resolve().parents[2]
    for key in wa.SOURCES[3:6]:
        require(
            (local / key).read_bytes().replace(b"\r\n", b"\n")
            == (worker_repo / key).read_bytes().replace(b"\r\n", b"\n"),
            "Source drift " + key,
        )
    folder = direct / "XY"
    with (folder / wa.MODEL).open("rb") as stream:
        text = stream.read(14 * 1024**2).decode()
    decoder = json.JSONDecoder()
    nodes, _ = decoder.raw_decode(text, text.index('"nodes":') + 8)
    shells, _ = decoder.raw_decode(text, text.index('"shells":') + 9)
    mapping = wa.read(folder / wa.MAP)
    selected = set(wa.read(folder / wa.TRANSFER)["wall_tags"])
    panels = {
        int(k): r for k, r in wa.read(folder / wa.PANELS)["panel_assignments"].items()
    }
    count = Counter()
    wall = {}
    for e in shells:
        if e["category"] != "SHEAR WALL" or e["object"] not in audit["areas"]:
            continue
        k = e["object"]
        tag = mapping["AREA:" + k][count[k]]
        count[k] += 1
        require(
            tag not in wall and (tag not in panels or panels[tag]["source_wall"] == k),
            "Duplicate or wrong shell",
        )
        wall[tag] = e
    require(
        set(wall) == selected and panels.keys() <= wall.keys(),
        "Unexpected Direct panel register",
    )
    return {
        "nodes": {int(k): p for k, p in nodes.items()},
        "shells": wall,
        "panels": panels,
        "peer": wa.cards.peer_single_source(),
        "assignment": wa.read(folder / wa.GENERIC),
        "audit": audit,
    }


def card(props, peer, assignment, variant):
    require(variant in VARIANTS, "Unknown wall trial")
    (region,) = assignment["wall_regions"]
    require(
        region["property"] == props["property"]
        and props["thickness"] == region["thickness_m"] == 0.6,
        "Unexpected wall section",
    )
    if variant == "direct":
        return peer
    bars = region["reinforcement"]
    web = {"rho_x": bars["fsam_rouX_horizontal"], "rho_y": bars["fsam_rouY_vertical"]}
    return dict(assignment, fsam_panels={"web": web})


def matrix(api, tag, card, nu, fsam, use_fsam):
    """Either concrete-only FSAM with external bars, or peak-fitted plastic damage."""
    from components.validation.parameter_studies import CM

    if use_fsam:
        api.uniaxialMaterial(
            "ConcreteCM",
            tag,
            *(card[k] * (1000.0 if k in ("fpcc", "Ec", "ft") else 1.0) for k in CM),
        )
        api.nDMaterial(
            "FSAM",
            tag,
            0.0,
            BASE + 1,
            BASE + 1,
            tag,
            0.0,
            0.0,
            fsam["nu"],
            fsam["alpha"],
        )
    else:
        args = fit(
            (1000 * card["Ec"], nu, 1000 * card["ft"]),
            -card["fpcc"],
            -card["epcc"],
            bn_bounds=(0.5, 1.49),
        )
        api.nDMaterial(LAW, tag, *args)


def sections(api, props, peer, assignment, variant, panels):
    """Install once per empty cut. Reserve material and section tags BASE through BASE+99,999."""
    from components.nonlinear_time_history.core_wall_history import _define_layered_wall

    materials = card(props, peer, assignment, variant)
    t = props["thickness"]
    sx, sy = (t * materials["fsam_panels"]["web"][k] for k in ("rho_x", "rho_y"))
    require(
        0 < sx and 0 < sy and sx + sy < t and len(panels) <= 3000,
        "Invalid reinforcement or panel count",
    )

    def install(tag, layers):
        mats, depths = layers[::2], layers[1::2]
        require(
            len(depths) == 7
            and min(depths) > 0
            and depths == depths[::-1]
            and mats == mats[::-1]
            and mats[:3] == (BASE + 12, BASE + 13, BASE + 14),
            "Invalid symmetric layer arrangement",
        )
        close(math.fsum(depths), t, "section thickness")
        close(2 * depths[1], sx, "horizontal reinforcement")
        close(2 * depths[2], sy, "vertical reinforcement")
        api.section("LayeredShell", tag, 7, *layers)

    class Web:
        def uniaxialMaterial(self, kind, tag, *args):
            require(kind == "SteelMPF" and tag == 1, "Unexpected steel source")
            close(args[0], 1000 * materials["wall_steel"]["fyp"], "bar yield")
            api.uniaxialMaterial(kind, BASE + tag, *args)

        def nDMaterial(self, kind, tag, *args):
            if kind == LAW and tag == 11:
                if variant == "direct":
                    api.nDMaterial(kind, BASE + tag, *args)
                else:
                    matrix(
                        api,
                        BASE + tag,
                        materials["wall_concrete"],
                        props["nu"],
                        materials["fsam"],
                        variant == "fsam",
                    )
            else:
                require(
                    kind in ("PlateFromPlaneStress", "PlateRebar")
                    and tag in (12, 13, 14),
                    "Unexpected layer type",
                )
                api.nDMaterial(kind, BASE + tag, BASE + args[0], *args[1:])

        def section(self, kind, tag, count, *layers):
            require(kind == "LayeredShell" and count == 7, "Unexpected web factory")
            args = tuple(arg if i % 2 else BASE + arg for i, arg in enumerate(layers))
            if variant == "split":
                matrix(
                    api,
                    BASE + 20,
                    materials["wall_concrete"],
                    props["nu"],
                    materials["fsam"],
                    True,
                )
                api.nDMaterial(
                    "PlateFromPlaneStress",
                    BASE + 21,
                    BASE + 20,
                    1000 * materials["wall_concrete"]["Ec"] / (2 * (1 + props["nu"])),
                )
                args = (*args[:6], BASE + 21, *args[7:])
            install(BASE + tag, args)

    web = BASE + _define_layered_wall(Web(), props, materials)
    out = {}
    for i, (element, row) in enumerate(sorted(panels.items())):
        tag = BASE + 10000 + 2 * i
        depth = row["effective_core_depth_m"]
        cover = (t - sx - sy - depth) / 2.0
        close(row["total_thickness_m"], t, "panel thickness")
        close(
            row["confined_initial_modulus_mpa"], props["E"] / 1000, "confined modulus"
        )
        require(cover > 0 and depth > 0, "Invalid core")
        if variant == "direct":
            close(cover, row["outer_concrete_each_m"], "Direct cover")
        fc, eps, ec = (
            row[k]
            for k in (
                "confined_peak_mpa",
                "confined_peak_strain",
                "confined_initial_modulus_mpa",
            )
        )
        require(fc > 0 and eps > 0 and ec > fc / eps, "Invalid confined envelope")
        close(row["compression_shape"], ec / (ec - fc / eps), "compression shape")
        core = dict(
            peer["wall_concrete"],
            fpcc=-fc,
            epcc=-eps,
            Ec=ec,
            rc=row["compression_shape"],
        )
        matrix(api, tag, core, props["nu"], peer["fsam"], variant != "fitted")
        api.nDMaterial(
            "PlateFromPlaneStress", tag + 1, tag, props["E"] / (2 * (1 + props["nu"]))
        )
        outer = (BASE + 12, cover, BASE + 13, sx / 2, BASE + 14, sy / 2)
        install(
            tag,
            (
                *outer,
                tag + 1,
                depth,
                BASE + 14,
                sy / 2,
                BASE + 13,
                sx / 2,
                BASE + 12,
                cover,
            ),
        )
        out[element] = tag
    return web, out


def cases(direct, data):
    """Project the frozen XY master prefix onto each wall centreline in X."""
    direct = Path(direct).resolve()
    gravity = direct.parents[1] / "SharedGravity/M6/Seismic_Storeys.csv"
    require(wa.digest(gravity) == GRAVITY, "Unreviewed gravity cut")
    with gravity.open(encoding="utf-8-sig", newline="") as f:
        loads = {int(r["storey"]): float(r["wall_X_kN"]) for r in csv.DictReader(f)}
    with (direct / "XY/Storey_Centre_History.csv").open("rb") as f:
        raw = b"".join(f.readline() for _ in range(1 + 25 * 427))
    require(hashlib.sha256(raw).hexdigest() == MOTION, "Unreviewed XY master prefix")
    rows = list(csv.DictReader(raw.decode().splitlines()))
    cuts = []
    for key, level, node in CUTS:
        elems = {t: s for t, s in data["shells"].items() if s["object"] == key}
        coords = {
            n: data["nodes"][n]
            for n in sorted({n for s in elems.values() for n in s["nodes"]})
        }
        low, high = (level - 1) * 3.8, level * 3.8
        base = [n for n, p in coords.items() if abs(p[2] - low) < 1e-7]
        top = [n for n, p in coords.items() if abs(p[2] - high) < 1e-7]
        y = coords[node][1]
        boundary = {t: data["panels"][t] for t in elems if t in data["panels"]}
        require(
            len(elems) == 10
            and len(boundary) == 5
            and len(coords) == 18
            and len(base) == len(top) == 3
            and all(p[1] == y for p in coords.values())
            and sorted(coords[n][0] for n in top) == [12, 13, 14],
            "Unexpected cut geometry",
        )
        path = [
            (
                float(r["time_s"]),
                3.8 * float(r["drift_X"])
                - (y - float(r["master_Y_m"])) * float(r["interstorey_RZ_rad"]),
            )
            for r in rows
            if int(r["storey"]) == level
        ]
        require(
            len(path) == 427
            and path[0] == (0.0, 0.0)
            and path[-1][0] == 3.30
            and all(
                a[0] < b[0] and math.isfinite(b[1]) for a, b in itertools.pairwise(path)
            ),
            "Bad motion",
        )
        cuts.append(
            {
                "area": key,
                "level": level,
                "node": node,
                "base": base,
                "top": top,
                "coords": coords,
                "elems": elems,
                "panels": boundary,
                "path": path,
                "axial_kN": loads[level] * 2 / 16,
            }
        )
    return cuts


def run(api, data, cut, variant, subdivision, history=None):
    """Quasistatic protocol with one path and spacing. No cutback or continuation on rejection."""
    import numpy as np

    require(subdivision in (1, 2), "Unknown step spacing")
    api.wipe()
    try:
        api.model("basic", "-ndm", 3, "-ndf", 6)
        coords, top, base = cut["coords"], cut["top"], cut["base"]
        props = next(iter(cut["elems"].values()))["properties"]
        for n, p in coords.items():
            api.node(n, *p)
        for n in base:
            api.fix(n, 1, 1, 1, 1, 1, 1)
        web, indices = sections(
            api, props, data["peer"], data["assignment"], variant, cut["panels"]
        )
        for tag, el in cut["elems"].items():
            require(el["properties"] == props, "Mixed wall properties")
            api.element("ShellMITC4", tag, *el["nodes"], indices.get(tag, web))
        # Constant axial force after the first unit of analysis time. Restrict top UY and RZ.
        api.timeSeries("Path", 1, "-dt", 1.0, "-values", 0.0, 1.0, "-useLast")
        api.pattern("Plain", 1, 1)
        weights = {
            n: cut["axial_kN"] * (0.5 if coords[n][0] == 13 else 0.25) for n in top
        }
        for n in top:
            api.load(n, 0.0, 0.0, -weights[n], 0.0, 0.0, 0.0)
            api.fix(n, 0, 1, 0, 0, 0, 1)
        clock, disp = np.transpose(cut["path"])
        api.timeSeries(
            "Path", 2, "-dt", 1.0, "-values", 0.0, *disp.tolist(), "-useLast"
        )
        api.pattern("Plain", 2, 2)
        for n in top:
            api.sp(n, 1, 1.0)
        api.constraints("Transformation")
        api.numberer("RCM")
        api.system("UmfPack")
        api.test("NormUnbalance", 1e-5, 24)
        api.algorithm("Newton")
        api.integrator("LoadControl", 0.125)
        api.analysis("Static")

        free = np.array(
            [
                [
                    n not in base and (n not in top or j not in (0, 1, 5))
                    for j in range(6)
                ]
                for n in coords
            ]
        )
        lever = np.array(list(coords.values())) - np.mean(
            [coords[n] for n in base], axis=0
        )
        loads = np.array([weights.get(n, 0.0) for n in coords])
        top_idx = [list(coords).index(n) for n in top]
        bottom_idx = [list(coords).index(n) for n in base]
        start = perf_counter()
        elapsed = 0.0
        errors = np.zeros(4)
        samples = []
        iter_sum = 0
        max_iter = 0
        gravity_steps = 8
        calls = gravity_steps + (len(disp) - 1) * subdivision
        status = "complete"
        for j in range(1, calls + 1):
            if j == gravity_steps + 1:
                api.integrator("LoadControl", 1.0 / subdivision)
            tick = perf_counter()
            code = api.analyze(1)
            elapsed += perf_counter() - tick
            count = api.testIter()
            iter_sum += count
            max_iter = max(max_iter, count)
            if code:
                status = "rejected"
                break
            ix = max(j - gravity_steps, 0) / subdivision
            g = min(j / gravity_steps, 1.0)
            close(api.getTime(), g + ix, "analysis clock")
            u = float(np.interp(ix, np.arange(len(disp)), disp))
            t = float(np.interp(ix, np.arange(len(disp)), clock))
            top_disp = np.array([api.nodeDisp(n) for n in top])
            require(
                np.isfinite(top_disp).all()
                and np.max(np.abs(top_disp[:, (0, 1, 5)] - [u, 0, 0])) < 1e-10,
                "Wrong top displacement",
            )
            api.reactions()
            reactions = np.array([api.nodeReaction(n) for n in coords])
            require(np.isfinite(reactions).all(), "Invalid force")
            residual = np.where(free, reactions, 0.0)
            external = reactions - residual
            external[:, 2] -= loads * g
            resultant = external.sum(axis=0)
            resultant[3:] += np.cross(lever, external[:, :3]).sum(axis=0)
            err = [
                abs(residual[:, :3]).max(),
                abs(residual[:, 3:]).max(),
                abs(resultant[:3]).max(),
                abs(resultant[3:]).max(),
            ]
            errors = np.maximum(errors, err)
            if j >= gravity_steps:
                shear = float(reactions[top_idx, 0].sum())
                base_shear = float(reactions[bottom_idx, 0].sum())
                shortening = -float(top_disp[:, 2] @ loads[top_idx]) / cut["axial_kN"]
                samples.append((t, u, shear, base_shear, shortening, *err, count))
        wall = perf_counter() - start
        if not samples:
            return {
                "area": cut["area"],
                "variant": variant,
                "subdivision": subdivision,
                "status": "gravity_rejected",
                "complete": False,
                "gravity_failed_step": j,
                "code": code,
                "iterations": iter_sum,
                "max_iterations": max_iter,
                "solve_s": elapsed,
                "wall_s": wall,
            }
        work = math.fsum(
            (b[1] - a[1]) * (b[2] + a[2]) / 2 for a, b in itertools.pairwise(samples)
        )
        if history is not None:
            history.extend(samples)
        return {
            "area": cut["area"],
            "variant": variant,
            "subdivision": subdivision,
            "status": status,
            "complete": status == "complete",
            "code": code,
            "residual_screen": bool(
                max(errors[0], errors[2]) < 1e-4 and max(errors[1], errors[3]) < 1e-3
            ),
            "accepted_steps": len(samples) - 1,
            "iterations": iter_sum,
            "max_iterations": max_iter,
            "last_s": samples[-1][0],
            "gravity_shortening_mm": 1000 * samples[0][4],
            "peak_shear_kN": max(abs(row[2]) for row in samples),
            "end_shear_kN": samples[-1][2],
            "end_shortening_mm": 1000 * samples[-1][4],
            "signed_work_kNm": work,
            "max_free_force_kN": float(errors[0]),
            "max_free_moment_kNm": float(errors[1]),
            "max_force_error_kN": float(errors[2]),
            "max_moment_error_kNm": float(errors[3]),
            "solve_s": elapsed,
            "wall_s": wall,
        }
    finally:
        api.wipe()


FIELDS = (
    "time_s",
    "ux_m",
    "top_shear_kN",
    "base_shear_kN",
    "shortening_m",
    "free_force_kN",
    "free_moment_kNm",
    "force_error_kN",
    "moment_error_kNm",
    "iterations",
)


def coupons(api, data, cuts):
    """Check free-lateral monotonic matrix peaks, independently of the steel and shell."""
    from .m6_wall_law_calibration import verify_curve
    from .m6_wall_law_trial import compress

    web = data["assignment"]["wall_concrete"]
    direct = data["peer"]["wall_concrete"]
    common = (1000 * web["Ec"], 0.2, 1000 * web["ft"])
    targets = {(-web["fpcc"], -web["epcc"])}
    targets.update(
        (r["confined_peak_mpa"], r["confined_peak_strain"])
        for c in cuts
        for r in c["panels"].values()
    )
    results = []
    for fc, ecc in sorted(targets):
        args = fit(common, fc, ecc, bn_bounds=(0.5, 1.49))
        curve, err = compress(api, args, 0, ecc, 2000)
        results.append(
            dict(
                fc_mpa=fc,
                strain=ecc,
                args=args,
                error=err,
                **verify_curve(curve, 2000, fc, ecc, common[0]),
            )
        )
    # Keep the coarser coupon too. A small pre-peak reversal can appear at the damage threshold.
    coarse, _ = compress(api, results[0]["args"], 0, -web["epcc"], 1000)
    dips = [
        [x, y, u, v]
        for (x, y), (u, v) in itertools.pairwise(coarse)
        if u < -web["epcc"] * 0.99 and v < y
    ]
    args = [1000 * direct["Ec"], 0.2, 1000 * direct["ft"], -1000 * direct["fpcc"]]
    curve, err = compress(api, args, 0, 0.007, 1000)
    eps, fc = max(curve, key=lambda pair: pair[1])
    require(curve[0][0] < eps < curve[-1][0], "Direct peak not bracketed")
    return {
        "fitted": results,
        "web_1000_prepeak_dips": dips,
        "direct_web": {"args": args, "peak_mpa": fc, "peak_strain": eps, "error": err},
    }


def compare(reference, other, stride=1):
    """Compare aligned signed histories. Never use peaks from different terminal stations."""
    common = other[::stride]
    require(
        reference and len(reference) == len(common) and (len(other) - 1) % stride == 0,
        "Incomplete pair",
    )
    for a, b in zip(reference, common, strict=True):
        close(a[0], b[0], "pair clock")
        close(a[1], b[1], "pair displacement")
    peak = max(abs(r[2]) for r in reference)
    require(peak > 0, "Empty shear range")
    peak_other = max(abs(r[2]) for r in other)

    def work(rows):
        return math.fsum(
            (b[1] - a[1]) * (b[2] + a[2]) / 2 for a, b in itertools.pairwise(rows)
        )

    return {
        "end_s": reference[-1][0],
        "peak_change_pct": 100 * (peak_other / peak - 1),
        "max_history_difference_pct_of_peak": 100
        * max(abs(a[2] - b[2]) for a, b in zip(reference, common, strict=True))
        / peak,
        "work_change_kNm": work(other) - work(reference),
    }


def benchmark(api, data, cuts, writer, repeats):
    """Interleave variants and separate fixed-endpoint timing from rejection diagnostics."""
    results = []
    paired = []
    comparison = []
    names = tuple(v for v in VARIANTS if v != "fsam")
    for c in cuts:
        prefix = dict(c, path=[p for p in c["path"] if p[0] <= 2.2 + 1e-9])
        require(prefix["path"][-1][0] == 2.2, "Missing common endpoint")
        print("Wall", c["area"], flush=True)
        samples = {}
        timed = {v: [] for v in names}
        for rep in range(repeats):
            for v in names[rep % len(names) :] + names[: rep % len(names)]:
                h = []
                result = run(api, data, prefix, v, 1, h)
                require(result["complete"], "Benchmark interval did not complete")
                if rep == 0:
                    samples[v] = h
                require(h == samples[v], "Repeated native response changed")
                timed[v].append(result)
        for v in names:
            timing = timed[v]
            medians = {
                k: statistics.median(r[k] for r in timing)
                for k in ("wall_s", "solve_s")
            }
            direct = statistics.median(r["solve_s"] for r in timed["direct"])
            h = []
            result = run(api, data, prefix, v, 2, h)
            require(result["complete"], "Midpoint benchmark interval did not complete")
            paired.append(
                {
                    "area": c["area"],
                    "variant": v,
                    "coarse": timing[0],
                    "fine": result,
                    "timing_s": {k: [r[k] for r in timing] for k in medians},
                    "medians": medians,
                    "solve_speedup_vs_direct": direct / medians["solve_s"],
                    "step_sensitivity": compare(samples[v], h, 2),
                    "vs_direct": compare(samples["direct"], samples[v]),
                    "vs_matched": compare(samples["matched"], samples[v]),
                }
            )
        for v in VARIANTS:
            h = []
            for n in (1, 2):
                rows = []
                result = run(api, data, c, v, n, rows)
                results.append(result)
                for row in rows:
                    writer.writerow([c["area"], v, n, *row])
                if v == "fsam":
                    continue
                original = samples[v]
                if n == 1:
                    require(
                        rows[: len(original)] == original, "Different repeated prefix"
                    )
                    h = rows
                elif len(h) == len(c["path"]) and result["complete"]:
                    comparison.append(
                        dict(area=c["area"], variant=v, **compare(h, rows, 2))
                    )
    return {"benchmark": paired, "full": results, "complete_step_checks": comparison}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct", type=Path)
    parser.add_argument("--worker-repo", type=Path, required=True)
    parser.add_argument("--repeats", type=int, choices=(3, 4, 5), default=4)
    parser.add_argument("--run-name", default="Comparison")
    args = parser.parse_args()
    require(
        args.run_name.isalnum() and len(args.run_name) < 40,
        "Use a short plain run name",
    )
    direct = args.direct.resolve()
    out = direct / "Window_245_345" / "WallTrial" / args.run_name
    require(out.resolve() == out, "Redirected trial folder")
    data = load_inputs(direct, args.worker_repo)
    cuts = cases(direct, data)
    api = native()
    require(
        str(api.version()) == "3.8.0",
        "Native version differs from reviewed calibration",
    )
    out.mkdir(parents=True, exist_ok=False)
    report = {
        "scope": "Isolated quasistatic cuts only. No tower state or engineering acceptance.",
        "version": api.version(),
        "audit_lock": wa.LOCK,
        "gravity_sha256": GRAVITY,
        "motion_prefix_sha256": MOTION,
        "repeats": args.repeats,
        "source_sha256": wa.digest(Path(__file__)),
        "cuts": [
            {
                "area": c["area"],
                "level": c["level"],
                "node": c["node"],
                "axial_kN": c["axial_kN"],
                "tags": sorted(c["elems"]),
                "boundary": sorted(c["panels"]),
            }
            for c in cuts
        ],
        "coupons": coupons(api, data, cuts),
    }
    traces = out / "History.csv"
    with traces.open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("area", "variant", "subdivision", *FIELDS))
        report.update(benchmark(api, data, cuts, writer, args.repeats))
    report["history_sha256"] = wa.digest(traces)
    text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False)
    with (out / "Report.json").open("x", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    print(out / "Report.json")


if __name__ == "__main__":
    main()
