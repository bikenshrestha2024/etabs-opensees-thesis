"""Kobe nominal screen, prescribed terminal paths. [REF layout_replay.py.md]"""

import argparse
import csv
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from . import m6_fvd_clock as clock

require = clock.require
STEP = 0.00125


def geometry(links, nodes):
    result = []
    for link in links:
        i, j = link["nodes"]
        require([i, j] == [link["node_i"], link["node_j"]], "Link order")
        a, b = nodes[str(i)], nodes[str(j)]
        length = math.dist(a, b)
        require(
            link["axis"] in ("X", "Y")
            and abs(length - math.hypot(6, 3.8)) < 1e-8
            and abs(max(a[2], b[2]) - 3.8 * link["storey"]) < 1e-8
            and abs(abs(a[2] - b[2]) - 3.8) < 1e-8
            and abs(a[int(link["axis"] == "X")] - b[int(link["axis"] == "X")]) < 1e-8,
            "Link geometry",
        )
        result.append({"solver_tag": link["tag"], "chord_mm": length * 1000})
    return result


def check_table(rows, links, cd, peaks):
    selected = [r for r in rows if r["scale"] == "1.0"]
    require(len(selected) == len(links), "Nominal row count")
    for i, (row, link) in enumerate(zip(selected, links, strict=True)):
        require(
            all(row[k] == str(link[k]) for k in ("tag", "axis", "bay", "storey"))
            and float(row["Cd"]) == cd[i] == 5471,
            "Nominal link identity",
        )
    names = ("force_kN", "piston_mm", "speed_m_s", "work_kJ")
    errors = {}
    for name, values in zip(names, peaks, strict=True):
        observed = np.array([float(row[name]) for row in selected])
        errors[name] = float(np.max(abs(values - observed)))
        require(errors[name] < 1e-7, f"Reconstruction {name}")
    return errors


def reconstruct(screen, motion, modes, links, folder, cd):
    require(
        motion.dt_s == 8 * STEP and abs(motion.duration_s - 40.94) < 1e-9, "Kobe clock"
    )
    ticks = np.arange(4094 * 8 + 1)
    t = ticks * STEP
    ag = np.column_stack(
        [np.interp(ticks, ticks[::8], a) for a in (motion.x_m_s2, motion.y_m_s2)]
    )
    h, pf, pp, pv, e, _, _, err, ref = screen.layout_kernel.integrate(
        ag,
        STEP,
        1,
        2 * np.pi / modes["periods"],
        modes["gammas"],
        modes["axial"],
        np.full(len(cd), screen.K),
        cd,
    )
    require(ref > 0 and err / ref < 0.001 and np.isfinite(h).all(), "Screen energy")
    u = h[:, :96] @ modes["axial"].T
    v = h[:, 96:192] @ modes["axial"].T
    f = h[:, 192:].copy()
    del h
    with (folder / "Devices.csv").open(encoding="utf-8-sig", newline="") as handle:
        errors = check_table(csv.DictReader(handle), links, cd, (pf, pp * 1000, pv, e))
    with np.load(folder / "History.npz") as history:
        for name, a in (
            ("time_s", t[::8]),
            ("force_kN", f[::8]),
            ("link_mm", 1000 * u[::8]),
            ("piston_mm", 1000 * (u[::8] - f[::8] / screen.K)),
        ):
            saved = history[name]
            require(
                saved.shape == a.shape and np.max(abs(saved - a)) < 1e-8,
                f"Reconstruction {name}",
            )
            errors["history_" + name] = float(np.max(abs(saved - a)))
    return t, u, v, f, e, errors


def compare(t, u, v, f, e, native, k):
    """Each history difference uses the same signed force ordinates."""
    require(
        f.shape == native.shape == u.shape == v.shape
        and f.shape == (len(t), len(e))
        and np.all(np.diff(t) > 0)
        and np.all(e > 0)
        and k > 0,
        "Comparison grid",
    )
    peak = abs(f).max(axis=0)
    piston = 1000 * abs(u - f / k).max(axis=0)
    require(np.all(peak > 0) and np.all(piston > 0), "Zero denominator")
    terminal = clock.work(t, v, native)
    spring = (native[-1] ** 2 - native[0] ** 2) / (2 * k)
    diss = terminal - spring
    diff = native - f
    idx = abs(diff).argmax(axis=0)
    signed = diff[idx, np.arange(len(e))]
    metrics = {
        "ref_peak_kN": peak,
        "native_peak_kN": abs(native).max(axis=0),
        "signed_error_kN": signed,
        "error_at_s": t[idx],
        "force_history_error_pct": 100 * abs(signed) / peak,
        "ref_piston_mm": piston,
        "native_piston_mm": 1000 * abs(u - native / k).max(axis=0),
        "piston_history_error_pct": 100 * 1000 * abs(signed) / k / piston,
        "ref_work_kJ": e,
        "terminal_kJ": terminal,
        "spring_change_kJ": spring,
        "native_work_kJ": diss,
        "work_error_pct": 100 * abs(diss - e) / e,
    }
    require(all(np.isfinite(a).all() for a in metrics.values()), "Nonfinite metric")
    return metrics


def refinement(coarse_abs, fine, ref):
    """Compare step sizes against the same reference at every common knot."""
    require(
        fine.shape == ref.shape
        and fine.ndim == 2
        and len(fine) % 2 == 1
        and coarse_abs.shape == (fine.shape[1],),
        "Refinement grid",
    )
    fine_abs = abs(fine[::2] - ref[::2]).max(axis=0)
    require(
        np.isfinite(coarse_abs).all() and np.isfinite(fine_abs).all(),
        "Refinement errors",
    )
    return {
        "links_improved": int((fine_abs < coarse_abs).sum()),
        "max_coarse_error_kN": float(coarse_abs.max()),
        "max_fine_error_kN": float(fine_abs.max()),
    }


def case(screen, op, layout, motion, modes, links, geo):
    folder = screen.ROOT / "Runs" / screen.case_id(layout, motion)
    identity = screen.identity(screen.ROOT, layout, motion)
    screen.validate(folder, identity)
    receipt = screen.sha(folder / "Complete.json")
    cd = screen.configuration(links, 1.0)
    cards = [
        {"K": screen.K, "Cd": float(c), "alpha": link["parameters"]["alpha"]}
        for c, link in zip(cd, links, strict=True)
    ]
    t, u, v, f, e, errors = reconstruct(screen, motion, modes, links, folder, cd)
    result = {
        "identity": identity,
        "receipt_sha256": receipt,
        "reconstruction_abs": errors,
    }
    rows = []
    coarse_abs = np.zeros(len(links))
    for name, s in (("coarse", 2), ("fine", 1)):
        ts = t[::s]
        try:
            vel, force, compat = clock.replay(op, geo, cards, ts, u[::s], v[::s], ts)
        finally:
            op.wipe()
        metrics = compare(ts, u[::s], vel, f[::s], e, force, screen.K)
        if s == 2:
            coarse_abs = abs(metrics["signed_error_kN"])
        else:
            result["common_knots"] = refinement(coarse_abs, force, f)
        stats = {
            "dt_s": STEP * s,
            "samples": len(ts),
            "max_disp_error_m": float(compat[0]),
            "max_vel_error_m_s": float(compat[1]),
            "total_native_work_kJ": float(metrics["native_work_kJ"].sum()),
            "total_ref_work_kJ": float(e.sum()),
        }
        for key, values in metrics.items():
            if key.endswith("_pct"):
                stats["max_" + key] = float(values.max())
        result[name] = stats
        print(layout, motion.orientation, name, stats, flush=True)
        for j, link in enumerate(links):
            rows.append(
                dict(
                    layout=layout,
                    orientation=motion.orientation,
                    dt_s=STEP * s,
                    **{
                        k: link[k]
                        for k in ("tag", "axis", "storey", "bay", "node_i", "node_j")
                    },
                    **{k: float(a[j]) for k, a in metrics.items()},
                )
            )
        del vel, force
    screen.validate(folder, identity)
    require(screen.sha(folder / "Complete.json") == receipt, "Receipt changed")
    return result, rows


def run(layout, cache):
    os.environ["NUMBA_CACHE_DIR"] = str(cache.resolve())
    import openseespy.opensees as op
    import psutil

    from components.sections import devices

    from . import layout_screen as screen
    from .suite_inputs import load_pair

    require(psutil.virtual_memory().available > 1024**3, "Low available memory")
    modes, links = screen.basis(screen.ROOT, layout)
    require(screen.K == 362478.46104403114 and screen.CD == 5471, "Nominal constants")
    folder = screen.ROOT / "Bases" / layout
    model = folder / "model" / "OpenSees_Complete_Model_Data_V118.json"
    require(
        screen.sha(model) == screen.read(folder / "Basis.json")["model"], "Basis model"
    )
    with model.open(encoding="utf-8") as stream:
        prefix = stream.read(4 * 1024 * 1024)
    nodes, _ = json.JSONDecoder().raw_decode(prefix.split('"nodes":', 1)[1].lstrip())
    geo = geometry(links, nodes)
    del nodes, prefix
    summary = {
        "schema": 1,
        "layout": layout,
        "event": "Kobe",
        "links": len(links),
        "Cd": screen.CD,
        "K": screen.K,
        "alpha": 0.4,
        "scope": "Prescribed nominal modal link motion only. No structural feedback or building qualification.",
        "opensees": op.version(),
        "sources": {
            p.name: screen.sha(p)
            for p in map(Path, (__file__, clock.__file__, devices.__file__))
        },
        "cases": {},
    }
    rows = []
    for axis in ("XY", "YX"):
        require(psutil.virtual_memory().available > 1024**3, "Low available memory")
        motion = load_pair(screen.DEFAULT_RECORDS, "Kobe", axis)
        summary["cases"][axis], extra = case(
            screen, op, layout, motion, modes, links, geo
        )
        rows.extend(extra)
    dest = cache.parent / "result"
    dest.mkdir()
    screen.csv_table(dest / "Links.csv", rows)
    summary["links_sha256"] = screen.sha(dest / "Links.csv")
    (dest / "Summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", required=True, choices=("M2", "M4", "M6"))
    layout = parser.parse_args().layout
    root = Path("Layouts_Study")
    require(
        all(
            (root / "Runs" / f"{layout}_Kobe_{axis}" / "Complete.json").is_file()
            for axis in ("XY", "YX")
        ),
        "Both Kobe receipts required",
    )
    out = root / "Replay" / layout
    require(out.parent.resolve() == root.resolve() / "Replay", "Redirected output")
    require(not out.exists(), "Replay already exists")
    out.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as stage:
        result = run(layout, Path(stage) / "jit")
        result.rename(out)


if __name__ == "__main__":
    main()
