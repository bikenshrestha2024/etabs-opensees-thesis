"""Replay 40 native Maxwell links on prescribed M6 XY histories. See m6_fvd_clock.py.md."""

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

END = 2.8


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inputs(folder):
    """Select a complete accepted prefix, preserving its original time increments."""
    hashes = {}

    def load(name):
        raw = (folder / name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    scope = load("Native_Assembly_And_Gravity.json")["scope"]
    plan = load("Native_Device_Assignment.json")
    links = plan["links"]
    require(
        (scope["layout"], scope["orientation"], scope["header_attachment"])
        == ("M6", "XY", "SHARED_NODES")
        and scope["model_sha256"] == plan["model_sha256"]
        and plan["active"] == len(links) == len({l["solver_tag"] for l in links}) == 40,
        "Different shared XY model or link count",
    )
    cards = [plan["selected"][l["group"]] for l in links]
    require(
        all((c["Cd"], c["alpha"]) == (5471, 0.4) and c["K"] > 0 for c in cards),
        "Changed damper properties",
    )
    name = "Native_Device_History.csv"
    with (folder / name).open("rb") as f:
        lines = [next(f)]
        for line in f:
            if float(line.split(b",", 1)[0]) > END + 1e-9:
                break
            lines.append(line)
    raw = b"".join(lines)
    hashes["history_prefix"] = hashlib.sha256(raw).hexdigest()
    data = []
    for i, r in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))):
        link = links[i % len(links)]
        require(
            (
                int(r["element_tag"]),
                r["source_frame"],
                r["device_kind"],
                r["force_response_type"],
            )
            == (link["solver_tag"], link["source_frame"], "FVD", "basicForce"),
            "Device order or identity changed",
        )
        data.append(
            [
                float(r[k])
                for k in (
                    "time_s",
                    "relative_displacement_m",
                    "relative_velocity_m_s",
                    "signed_force_kN",
                )
            ]
        )
    a = np.asarray(data).reshape(-1, len(links), 4)
    time = a[:, 0, 0]
    require(
        np.isfinite(a).all()
        and (a[0] == 0).all()
        and np.all(a[:, :, 0] == time[:, None])
        and abs(time[-1] - END) < 1e-9
        and np.all(np.diff(time) > 0)
        and np.max(np.diff(time)) < 0.01000001,
        "Incomplete or nonfinite history",
    )
    return links, cards, time, a[:, :, 1], a[:, :, 2], a[:, :, 3], hashes


def replay(op, links, cards, time, u, v, clock):
    """Independent one-dimensional native elements with the measured axial u and v."""
    from components.sections.devices import define_fvd_material

    op.wipe()
    op.model("basic", "-ndm", 1, "-ndf", 1)
    op.node(1, 0.0)
    op.fix(1, 1)
    # An unforced independent oscillator supplies one free equation.
    op.node(2, 0.0)
    op.mass(2, 1.0)
    op.uniaxialMaterial("Elastic", 2, 10.0)
    op.element("zeroLength", 2, 1, 2, "-mat", 2, "-dir", 1)
    op.pattern("MultipleSupport", 1)
    op.timeSeries("Constant", 1, "-factor", 0.0)
    tags = [x["solver_tag"] for x in links]
    for i, (link, c) in enumerate(zip(links, cards, strict=True)):
        tag = tags[i]
        op.node(tag, link["chord_mm"] / 1000)
        define_fvd_material(
            op, material_tag=tag, K=c["K"], Cd=c["Cd"], alpha=c["alpha"]
        )
        op.element("twoNodeLink", tag, 1, tag, "-mat", tag, "-dir", 1)
        for j, values in enumerate((u, v)):
            op.timeSeries(
                "Path",
                2 * tag + j,
                "-time",
                *time,
                "-values",
                *values[:, i],
                "-useLast",
            )
        op.groundMotion(
            tag, "Plain", "-disp", 2 * tag, "-vel", 2 * tag + 1, "-accel", 1
        )
        op.imposedMotion(tag, 1, tag)
    op.constraints("Transformation")
    op.numberer("Plain")
    op.system("BandGeneral")
    op.test("NormDispIncr", 1e-8, 48, 0)
    op.algorithm("Newton")
    op.integrator("Newmark", 0.5, 0.25)
    op.analysis("Transient")
    out = np.zeros((len(clock), len(tags), 3))
    for k, t in enumerate(clock[1:], 1):
        require(
            op.analyze(1, float(t - op.getTime())) == 0
            and abs(op.getTime() - t) < 1e-10,
            "Failed prescribed step",
        )
        out[k] = [
            (
                op.nodeDisp(tag, 1),
                op.nodeVel(tag, 1),
                op.eleResponse(tag, "basicForce")[0],
            )
            for tag in tags
        ]
    require(np.isfinite(out).all(), "Nonfinite device response")
    errors = [
        max(
            np.max(abs(out[:, i, j] - np.interp(clock, time, val[:, i])))
            for i in range(len(tags))
        )
        for j, val in enumerate((u, v))
    ]
    require(max(errors) < 1e-9, f"Incompatible prescribed path {errors}")
    return out[:, :, 1], out[:, :, 2], errors


def work(t, velocity, force):
    power = velocity * force
    return np.sum((power[:-1] + power[1:]) * np.diff(t)[:, None] / 2, axis=0)


def compare(links, time, velocity, force, clock, v, f):
    """Compare signed force histories and work with identical quadrature knots."""
    require(
        all(len(t) > 1 and np.all(np.diff(np.round(t, 11)) > 0) for t in (time, clock)),
        "Repeated or decreasing clock",
    )
    _, i, j = np.intersect1d(
        np.round(time, 11), np.round(clock, 11), return_indices=True
    )
    require(
        len(i) >= 2
        and i[0] == j[0] == 0
        and i[-1] == len(time) - 1
        and j[-1] == len(clock) - 1
        and np.allclose(velocity[i], v[j], rtol=0, atol=1e-9),
        "Common clock mismatch",
    )
    ref = force[i]
    err = np.abs(f[j] - ref)
    scale = np.max(abs(ref), axis=0)
    w0 = work(time[i], velocity[i], ref)
    wt = work(time[i], v[j], f[j])
    wr = work(time, velocity, force)
    wc = work(clock, v, f)
    require(
        np.all(scale > 0) and np.all(w0 > 0) and np.all(wr > 0),
        "Invalid reference scale",
    )
    rows = []
    for k, l in enumerate(links):
        rows.append(
            {
                "tag": l["solver_tag"],
                "storey": l["level"],
                "axis": l["axis"],
                "peak_ref_common_kN": scale[k],
                "peak_trial_common_kN": np.max(abs(f[j, k])),
                "max_abs_delta_kN": np.max(err[:, k]),
                "time_of_max_delta_s": time[i[np.argmax(err[:, k])]],
                "max_delta_over_ref_peak_pct": 100 * np.max(err[:, k]) / scale[k],
                "peak_ref_all_kN": np.max(abs(force[:, k])),
                "peak_trial_all_kN": np.max(abs(f[:, k])),
                "work_ref_common_kJ": w0[k],
                "work_trial_common_kJ": wt[k],
                "work_ref_all_kJ": wr[k],
                "work_trial_all_kJ": wc[k],
            }
        )
    return rows, {
        "common_points": len(i),
        "steps": len(clock) - 1,
        "max_abs_delta_kN": np.max(err),
        "max_delta_over_ref_peak_pct": 100 * np.max(err / scale),
        "max_link_work_delta_common_pct": 100 * np.max(abs(wt / w0 - 1)),
        "work_ref_common_kJ": sum(w0),
        "work_trial_common_kJ": sum(wt),
        "work_ref_all_kJ": sum(wr),
        "work_trial_all_kJ": sum(wc),
        "work_common_delta_pct": 100 * (sum(wt) / sum(w0) - 1),
        "work_all_delta_pct": 100 * (sum(wc) / sum(wr) - 1),
    }


def main(root, variant):
    import openseespy.opensees as op
    import psutil

    proc = psutil.Process()
    proc.cpu_affinity([proc.cpu_affinity()[-1]])
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    dest = root / "Load_Path/Step_Trials/FVD"
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / variant
    require(not any(dest.glob(variant + ".*")), "Existing evidence is protected")
    links, cards, time, u, v, force, hashes = inputs(root / "Load_Path/SharedPair/XY")
    clock = (
        time
        if variant == "accepted"
        else np.linspace(0, END, 1 + round(END * 1000 / int(variant)))
    )
    try:
        vel, f, errors = replay(op, links, cards, time, u, v, clock)
    finally:
        op.wipe()
    rows, result = compare(links, time, v, force, clock, vel, f)
    result.update(
        {
            "version": op.version(),
            "clock": variant,
            "input_sha256": hashes,
            "source_points": len(time),
            "input_errors_u_v": errors,
            "working_set_MB": proc.memory_info().peak_wset / 1e6,
        }
    )
    print(json.dumps(result, allow_nan=False), flush=True)
    if variant == "accepted":
        require(
            result["max_abs_delta_kN"] < 1e-5,
            "Original clock did not reproduce signed forces",
        )
    with path.with_suffix(".csv").open("x", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    result["csv_sha256"] = hashlib.sha256(
        path.with_suffix(".csv").read_bytes()
    ).hexdigest()
    with path.with_suffix(".json").open("x") as file:
        json.dump(result, file, indent=2, allow_nan=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("clock", choices=("accepted", "5", "10", "20"))
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main(args.root, args.clock)
