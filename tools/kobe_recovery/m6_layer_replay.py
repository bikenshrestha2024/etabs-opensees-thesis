"""Replay the recorded panel 106138 strains. See m6_layer_replay.py.md for scope."""

import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

from .m6_concretecm_trial import parameters
from .m6_peak_control import limits
from .m6_wall_law_trial import LAW

SIGNS = ((-1, -1), (1, -1), (1, 1), (-1, 1))
NAMES = ("original", "fitted")
FIELDS = ("time_s", "ex", "ey", "gamma", "sx_kPa", "sy_kPa", "tau_kPa")


def geometry(nodes, coords, thickness):
    """Verify the actual plane and orientation before identifying local stresses with Y,Z."""
    x, y, z = coords[0]
    width, height = coords[1][1] - y, coords[3][2] - z
    if min(width, height, thickness) <= 0 or len(set(nodes)) != 4:
        raise ValueError("Invalid panel")
    for (i, j), point in zip(SIGNS, coords, strict=True):
        corner = (x, y + (1 + i) * width / 2, z + (1 + j) * height / 2)
        if math.dist(corner, point) > 1e-9:
            raise ValueError("Expected local X=global +Y and local Y=global +Z")
    return {
        "nodes": nodes,
        "coords": coords,
        "width": width,
        "height": height,
        "thickness": thickness,
    }


def integrate(panel, stresses):
    """Four-point B transpose times membrane stress over the centred layer, in kN."""
    w, h = panel["width"], panel["height"]
    dv = panel["thickness"] * w * h / 4
    result = [[0.0, 0.0] for _ in SIGNS]
    for (a, b), (sx, sy, tau) in zip(SIGNS, stresses, strict=True):
        xi, eta = a / math.sqrt(3), b / math.sqrt(3)
        for f, (i, j) in zip(result, SIGNS, strict=True):
            dx = i * (1 + j * eta) / (2 * w)
            dy = j * (1 + i * xi) / (2 * h)
            f[0] += dv * (sx * dx + tau * dy)
            f[1] += dv * (tau * dx + sy * dy)
    return result


def work(strains, stresses):
    """Signed open-path integral in kJ/m³ using engineering shear strain."""
    return math.fsum(
        (u - x) * (p + q) / 2
        for (a, b), (c, d) in zip(pairwise(strains), pairwise(stresses), strict=True)
        for x, u, p, q in zip(a, b, c, d, strict=True)
    )


def loops(t, g, tau):
    """Integrate between consecutive downward zero crossings of engineering shear."""
    area, crossings = 0.0, []
    for i, (a, b) in enumerate(pairwise(g)):
        if a > 0 >= b:
            f = a / (a - b)
            shear = tau[i] + f * (tau[i + 1] - tau[i])
            crossings.append(
                (t[i] + f * (t[i + 1] - t[i]), area - a * (tau[i] + shear) / 2)
            )
        area += (b - a) * (tau[i] + tau[i + 1]) / 2
    return [(a, b, end - start) for (a, start), (b, end) in pairwise(crossings)]


def load(study):
    law = study / "Load_Path/Law"
    cut = law / "Cuts"
    src = study / "XY_02"
    hashes = {}

    def read(path):
        with path.open("rb") as f:
            hashes[path.name] = hashlib.file_digest(f, "sha256").hexdigest()
        with path.open(encoding="utf-8-sig") as f:
            return json.load(f) if path.suffix == ".json" else list(csv.DictReader(f))

    info = read(cut / "original_XY_1_1.json")
    source = cut / "original_XY_1_1.layers.csv"
    history = read(cut / "original_XY_1_1.gravity.csv") + read(source)
    raw = read(cut / "original_XY_1_1.csv")
    model_file = src / "model/OpenSees_Complete_Model_Data_V118.json"
    m = read(model_file)
    if (
        info["panel"] != 106138
        or info["variant"] != "original"
        or info["model"] != hashes[model_file.name]
        or any(hashes[k] != v for k, v in info["files"].items())
    ):
        raise ValueError("Source cut or model changed")
    materials = read(src / "Confined_Wall_Panels.json")["panel_assignments"]["106138"]
    mapfile = read(src / "model/OpenSees_Complete_Element_Map_V118.json")
    wall = materials["source_wall"]
    tags = mapfile["AREA:" + wall]
    pieces = [
        r for r in m["shells"] if r["category"] == "SHEAR WALL" and r["object"] == wall
    ]
    piece = dict(zip(tags, pieces, strict=True))[106138]
    nodes = piece["nodes"]
    panel = geometry(
        nodes, [m["nodes"][str(n)] for n in nodes], materials["effective_core_depth_m"]
    )
    del m
    if nodes != [4074, 2434, 4080, 4075] or not math.isclose(
        panel["width"] * panel["height"], piece["area"]
    ):
        raise ValueError("Unexpected shell connectivity or area")
    fitted = read(law / "Calibrated.json")
    if fitted["assignments_sha256"] != hashes["Confined_Wall_Panels.json"]:
        raise ValueError("Fit for another panel set")
    args = fitted["by_section_tag"][str(materials["section_tag"])]
    if not all(
        math.isclose(x, y)
        for x, y in zip(args[:2], (piece["properties"]["E"], piece["properties"]["nu"]))
    ):
        raise ValueError("Different elastic properties")
    paths = [
        [
            [float(r[k]) for k in FIELDS]
            for r in history
            if int(r["gp"]) == gp and r["layer"] == "4"
        ]
        for gp in range(1, 5)
    ]
    times = [x[0] for x in paths[0]]
    if (
        len(times) != 5 + info["steps"]
        or times[4] != 0
        or times[-1] != info["accepted"]
        or any(a >= b for a, b in pairwise(times))
        or times[5:] != [float(r["time_s"]) for r in raw]
        or any([x[0] for x in p] != times for p in paths)
        or not all(math.isfinite(v) for p in paths for x in p for v in x)
    ):
        raise ValueError("Need synchronized gravity and dynamic histories")
    old = read(study / "Load_Path/Corner/slab_1_trace.json")
    (previous,) = [
        r["reaction_kN"]
        for r in old["trace"]
        if r["t"] == 2.59 and r["node"] == 4074 and r["dof"] == 3
    ]
    data = {"paths": paths, "cm": parameters(materials), "fitted": args}
    return data, panel, info, raw, previous, hashes


def model(op, data, name, path, shell):
    """Prescribe all in-plane DOFs. An isolated spring supplies one unrelated free equation."""
    from components.nonlinear_time_history.coupling_beam_probe import _trial_wall_steel
    from components.sections.verified_source_values import peer_b3_wall_cards

    op.wipe()
    ndf = 6 if shell else 2
    op.model("basic", "-ndm", 3 if shell else 2, "-ndf", ndf)
    if name == "original":
        cards = peer_b3_wall_cards()
        _trial_wall_steel(op, cards["steel_web"])
        op.uniaxialMaterial("ConcreteCM", 2, *data["cm"])
        op.nDMaterial(
            "FSAM",
            2,
            0.0,
            1,
            1,
            2,
            0.0,
            0.0,
            cards["fsam"]["nu"],
            cards["fsam"]["alpha"],
        )
    else:
        op.nDMaterial(LAW, 2, *data["fitted"])
    for n in (8, 9):
        op.node(n, *([2.0] * (3 if shell else 2)))
        op.fix(n, int(n == 8), *([1] * (ndf - 1)))
    op.uniaxialMaterial("Elastic", 3, 1.0)
    op.element("zeroLength", 2, 8, 9, "-mat", 3, "-dir", 1)
    trajectories = {}
    for n, (i, j) in enumerate(SIGNS, 1):
        x, y = (1 + i) / 2, (1 + j) / 2
        op.node(n, x, y, *([0.0] if shell else []))
        if shell:
            op.fix(n, 0, 0, 1, 1, 1, 1)
        for dof in (1, 2):
            tag = n * 10 + dof
            values = [r[1] * x + r[3] * y if dof == 1 else r[2] * y for r in path]
            trajectories[n, dof] = values
            op.timeSeries("Path", tag, "-dt", 1.0, "-values", 0.0, *values, "-useLast")
            op.pattern("Plain", tag, tag)
            op.sp(n, dof, 1.0)
    if shell:
        E, nu = data["fitted"][:2]
        op.nDMaterial("PlateFromPlaneStress", 3, 2, E / (2 * (1 + nu)))
        op.section("LayeredShell", 1, 3, 3, 0.1, 3, 0.1, 3, 0.1)
        op.element("ShellMITC4", 1, 1, 2, 3, 4, 1)
    else:
        op.element("quad", 1, 1, 2, 3, 4, 1.0, "PlaneStress", 2)
    op.constraints("Transformation")
    op.numberer("Plain")
    op.system("BandGeneral")
    op.algorithm("Linear")
    op.integrator("LoadControl", 1.0)
    op.analysis("Static")
    return trajectories


def run_gp(op, data, name, path):
    """Check the same strain immediately before commitment and after force refresh."""
    trajectories = model(op, data, name, path, True)
    query = (1, "material", 1, "fiber", 2)
    rows = []
    for i, row in enumerate(path):
        for (n, dof), series in trajectories.items():
            op.setNodeDisp(n, dof, series[i], "-commit")
        op.eleForce(1)
        before = op.eleResponse(*query, "stress")[:3]
        strain = op.eleResponse(*query, "strain")[:3]
        if op.analyze(1):
            raise RuntimeError(f"Failed shell replay at {row[0]}")
        committed = op.eleResponse(*query, "stress")[:3]
        op.eleForce(1)
        after = op.eleResponse(*query, "stress")[:3]
        strain2 = op.eleResponse(*query, "strain")[:3]
        if max(math.dist(v, row[1:4]) for v in (strain, strain2)) > 1e-15:
            raise ValueError("Prescribed shell strain mismatch")
        rows.append({"before": before, "committed": committed, "after": after})
    model(op, data, name, path, False)
    for item, row in zip(rows, path, strict=True):
        if op.analyze(1):
            raise RuntimeError(f"Failed independent quad at {row[0]}")
        stress = op.eleResponse(1, "stresses")
        if len(stress) != 12 or math.dist(stress, item["committed"] * 4) > 1e-6:
            raise ValueError("Independent plane-stress check failed")
        if name == "original":
            angles = op.eleResponse(1, "material", 1, "cracking_angles")
            if len(angles) != 2:
                raise ValueError("Missing FSAM angles")
            item["angles"] = angles
    return rows


def native(data):
    for key in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[key] = "1"
    import openseespy.opensees as op

    try:
        return {
            "version": op.version(),
            **{
                name: [run_gp(op, data, name, p) for p in data["paths"]]
                for name in NAMES
            },
        }
    finally:
        op.wipe()


def delta(item):
    return [a - b for a, b in zip(item["after"], item["before"], strict=True)]


def summary(paths, histories):
    points = []
    for gp, (path, history) in enumerate(zip(paths, histories, strict=True), 1):
        # Use the last gravity state as the origin of dynamic work.
        times = [r[0] for r in path[4:]]
        strain = [r[1:4] for r in path[4:]]
        stress = [v["after"] for v in history[4:]]
        principal = [limits(*s) for s in stress]
        shear = loops(times, [x[2] for x in strain], [s[2] for s in stress])
        points.append(
            {
                "gp": gp,
                "min_kPa": min(a for a, _ in principal),
                "max_kPa": max(b for _, b in principal),
                "max_abs_tau_kPa": max(abs(s[2]) for s in stress),
                "work_kJ_m3": work(strain, stress),
                "shear_loops_s_s_kJ_m3": shear,
                "shear_loop_kJ_m3": math.fsum(v for _, _, v in shear),
            }
        )
    return {
        "min_kPa": min(r["min_kPa"] for r in points),
        "max_kPa": max(r["max_kPa"] for r in points),
        "max_abs_tau_kPa": max(r["max_abs_tau_kPa"] for r in points),
        "mean_work_kJ_m3": math.fsum(r["work_kJ_m3"] for r in points) / 4,
        "mean_shear_loop_kJ_m3": math.fsum(r["shear_loop_kJ_m3"] for r in points) / 4,
        "points": points,
    }


def event(panel, out, i, observed, previous):
    gp4 = out["original"][3]
    jump = delta(gp4[i])
    original, fitted = (
        integrate(panel, [delta(p[i]) for p in out[name]]) for name in NAMES
    )
    return {
        "gp4_delta_sx_kPa": jump[0],
        "gp4_delta_sy_kPa": jump[1],
        "gp4_delta_tau_kPa": jump[2],
        "gp4_angles_before_rad": gp4[i - 1]["angles"],
        "gp4_angles_after_rad": gp4[i]["angles"],
        "predicted_4080_y_kN": original[2][0],
        "predicted_4074_z_kN": original[0][1],
        "observed_4080_y_kN": observed["r4080_y_kN"],
        "observed_max_abs_kN": observed["max_free_kN"],
        "previous_slab_4074_z_kN": previous,
        "fitted_4080_y_kN": fitted[2][0],
        "fitted_4074_z_kN": fitted[0][1],
        "all_delta_forces_YZ_kN": original,
        "fitted_minus_original_after_kPa": [
            [x - y for x, y in zip(b[i]["after"], a[i]["after"], strict=True)]
            for a, b in zip(out["original"], out["fitted"], strict=True)
        ],
    }


def process(data):
    child = subprocess.run(
        [sys.executable, "-B", "-m", "tools.kobe_recovery.m6_layer_replay", "--native"],
        cwd=Path(__file__).resolve().parents[2],
        input=json.dumps(data, allow_nan=False),
        text=True,
        stdout=subprocess.PIPE,
        check=True,
    )
    return json.loads(child.stdout)


def main(study):
    folder = study / "Load_Path/Law/Cyclic"
    folder.mkdir(exist_ok=True)
    report, traces = folder / "Replay.json", folder / "Stress.csv"
    if report.exists() or traces.exists():
        raise FileExistsError(folder)
    data, panel, info, raw, previous, hashes = load(study)
    first, second = process(data), process(data)
    paths = data["paths"]
    times = [r[0] for r in paths[0]]
    i = times.index(2.59)
    at = event(panel, first, i, info["at_259"], previous)
    max_error = max(
        abs(a - b)
        for p, h in zip(paths, first["original"], strict=True)
        for row, item in zip(p, h, strict=True)
        for a, b in zip(row[4:], item["after"], strict=True)
    )
    if max_error > 1e-6 or info["version"] != first["version"]:
        raise ValueError("Original-law replay does not reproduce the source")
    observed = {float(r["time_s"]): float(r["r4080_y_kN"]) for r in raw}
    events = []
    for k, t in enumerate(times):
        jumps = [delta(p[k]) for p in first["original"]]
        if any(abs(s) > 1e-6 for jump in jumps for s in jump):
            f = integrate(panel, jumps)
            events.append(
                {
                    "time_s": t,
                    "delta_kPa_by_gp": jumps,
                    "predicted_4080_y_kN": f[2][0],
                    "predicted_4074_z_kN": f[0][1],
                    "observed_4080_y_kN": observed.get(t),
                }
            )
    with traces.open("x", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "law",
                "gp",
                *FIELDS[:4],
                *(
                    f"{stage}_{k}"
                    for stage in ("before", "committed", "after")
                    for k in FIELDS[4:]
                ),
                "angle_A",
                "angle_B",
            ]
        )
        for name in NAMES:
            for gp, (path, history) in enumerate(
                zip(paths, first[name], strict=True), 1
            ):
                for r, h in zip(path, history, strict=True):
                    w.writerow(
                        [
                            name,
                            gp,
                            *r[:4],
                            *h["before"],
                            *h["committed"],
                            *h["after"],
                            *h.get("angles", ["", ""]),
                        ]
                    )
    receipt = {
        "scope": "Panel 106138 layer 4. Prescribed strains from the original roof cut, no global feedback.",
        "version": first["version"],
        "geometry": panel,
        "inputs_sha256": hashes,
        "stress_sha256": hashlib.sha256(traces.read_bytes()).hexdigest(),
        "gravity_steps": 5,
        "dynamic_steps": len(raw),
        "end_s": times[-1],
        "two_processes_equal": first == second,
        "max_recorded_stress_error_kPa": max_error,
        "at_259": at,
        "events": events,
        "summary": {name: summary(paths, first[name]) for name in NAMES},
        "max_jump_kPa": {
            name: max(abs(v) for p in first[name] for item in p for v in delta(item))
            for name in NAMES
        },
    }
    with report.open("x", encoding="utf8") as f:
        json.dump(receipt, f, allow_nan=False, indent=2)
    print(report)


if __name__ == "__main__":
    if sys.argv[1:] == ["--native"]:
        print(json.dumps(native(json.load(sys.stdin)), allow_nan=False))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("study", type=Path, help="Private M6_Edge_Kobe directory")
        main(parser.parse_args().study)
