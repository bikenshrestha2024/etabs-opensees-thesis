"""Restartable paired-motion screen using audited gravity-loaded bases.

[REF layout_screen.py.md] Run in One_Metre, never in an active solver.
"""

import argparse
import csv
import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

import numpy as np

from . import layout_kernel
from .suite_inputs import load_suite

ROOT = Path("Layouts_Study")
LAYOUTS = tuple(f"M{i}" for i in range(7))
LINKS = {"M2": 20, "M4": 20, "M6": 40}
K = 362478.46104403114
CD = 5471.0
SCALES = (1.0, 0.85, 1.15)
SENSITIVITY = ("Gorkha", "Loma Prieta")
DEFAULT_RECORDS = Path(__file__).resolve().parents[2] / "Input_Records_V141"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def case_id(layout, motion):
    return f"{layout}_{motion.event.replace(' ', '-')}_{motion.orientation}"


def basis(root, layout):
    folder = root / "Bases" / layout
    manifest = read(folder / "Basis.json")
    count = LINKS.get(layout, 0)
    require(
        layout in LAYOUTS
        and manifest["layout"] == layout
        and manifest["devices"] == count
        and manifest["mode_count"] == 96
        and manifest["shared"] is True,
        "Basis identity",
    )
    for name in ("Modes.npz", "Gravity.json", "Base_Transfer.json", "Plan.json"):
        require(
            sha(folder / name) == manifest["artifacts"][name],
            f"Changed {layout} {name}",
        )
    with np.load(folder / "Modes.npz") as f:
        modes = {key: np.ascontiguousarray(f[key]) for key in f}
    shapes = {
        "periods": (96,),
        "gammas": (96, 2),
        "stories": (25, 96, 3),
        "z_m": (25,),
        "axial": (count, 96),
        "hinge_force": (100, 96),
        "hinge_initial": (100,),
        "opening_id": (100,),
        "structural_mass": (2,),
        "pct": (2,),
    }
    require(
        all(
            modes[k].shape == v and np.isfinite(modes[k]).all()
            for k, v in shapes.items()
        ),
        "Modal arrays",
    )
    require(
        len(set(modes["opening_id"])) == 100
        and min(modes["periods"]) > 0
        and np.allclose(modes["z_m"], np.arange(1, 26) * 3.8),
        "Height, period or opening",
    )
    pct = 100 * (modes["gammas"] ** 2).sum(axis=0) / modes["structural_mass"]
    require(
        np.allclose(pct, modes["pct"]) and min(pct) >= 90 and max(pct) <= 100.00001,
        "Mass participation",
    )
    plan = read(folder / "Plan.json")
    links = plan["links"]
    require(
        plan["model_sha256"] == manifest["model"]
        and len(links) == len({r["tag"] for r in links}) == count,
        "Plan identity",
    )
    for level in (13, 25):
        n = 20 if (level == 13 and count or count == 40) else 0
        selected = [r for r in links if r["storey"] == level]
        require(
            len(selected) == n
            and sum(r["axis"] == "X" for r in selected) == n * 2 // 5,
            "Level allocation",
        )
    for r in links:
        p = r["parameters"]
        require(
            r["axis"] in ("X", "Y")
            and r["host"] in ("CT", "CO")
            and p["alpha"] == 0.4
            and p["K"] == K
            and p["Cd"] in (5471, 6283),
            "Device law",
        )
    return modes, links


def signed_peaks(values):
    return values[np.abs(values).argmax(axis=0), np.arange(values.shape[1])]


def response(modes, ag, hist):
    """Positive base follows the sum of support reactions in the retained subspace."""
    n = len(modes["periods"])
    q = hist[:, :n]
    w = 2 * np.pi / modes["periods"]
    gamma = modes["gammas"]
    shapes = modes["stories"][:, :, :2].transpose(1, 0, 2).reshape(n, -1)
    floors = (q @ shapes).reshape(len(q), -1, 2)
    heights = np.diff(modes["z_m"], prepend=0.0)
    drift = 100 * np.diff(floors, axis=1, prepend=0.0) / heights[None, :, None]
    restoring = (
        q * (w * w)
        + hist[:, n : 2 * n] * (0.05 * w)
        + hist[:, 2 * n :] @ modes["axial"]
    )
    base = -restoring @ gamma
    accel = ag - (restoring + ag @ gamma.T) @ shapes[:, -2:]
    return 1000 * floors, drift, base, accel


def solve(modes, ag, dt, cd, step):
    sub = round(dt / step)
    require(sub >= 1 and abs(sub * step - dt) < 1e-10, "Unaligned step")
    h, f, p, v, e, ext, damping, error, ref = layout_kernel.integrate(
        ag,
        dt,
        sub,
        2 * np.pi / modes["periods"],
        modes["gammas"],
        modes["axial"],
        np.full(len(cd), K),
        cd,
    )
    require(
        ref > 0 and error / ref < 0.001 and np.isfinite(h).all(),
        "Energy or stability check",
    )
    u, drift, base, accel = response(modes, ag, h)
    peak = np.concatenate(
        [
            abs(u[:, -1]).max(axis=0),
            abs(drift).max(axis=(0, 1)),
            abs(base).max(axis=0),
            abs(accel).max(axis=0),
            f,
            p,
            v,
            e,
        ]
    )
    require(np.isfinite(peak).all(), "Response")
    return peak, (h, u, drift, base, accel, f, p, v, e, ext, damping, error / ref)


def csv_table(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def export(folder, m, modal, result):
    h, u, d, b, a, *_ = result
    t = np.arange(len(h)) * m.dt_s
    forces = h[:, 192:]
    deformation = h[:, :96] @ modal["axial"].T
    piston = deformation - forces / K
    shear = h[:, :96] @ modal["hinge_force"].T + modal["hinge_initial"]
    require(np.all(np.isfinite(shear)), "Opening projection")
    o = modal["opening_id"]
    pk = signed_peaks(shear)
    csv_table(
        folder / "Openings.csv",
        [
            {
                "opening": int(tag),
                "gravity_kN": modal["hinge_initial"][i],
                "signed_peak_kN": pk[i],
                "time_s": t[abs(shear[:, i]).argmax()],
                "minimum_kN": shear[:, i].min(),
                "maximum_kN": shear[:, i].max(),
            }
            for i, tag in enumerate(o)
        ],
    )
    np.savez(
        folder / "History.npz",
        time_s=t,
        floor_mm=u,
        drift_pct=d,
        base_kN=b,
        roof_abs_acc_m_s2=a,
        force_kN=forces,
        link_mm=1000 * deformation,
        piston_mm=1000 * piston,
        opening_id=o,
        opening_kN=shear,
    )
    fields = [
        "time_s",
        "roof_X_mm",
        "roof_Y_mm",
        "base_X_kN",
        "base_Y_kN",
        "max_abs_drift_X_pct",
        "max_abs_drift_Y_pct",
        "roof_ax_m_s2",
        "roof_ay_m_s2",
        "story13_X_deformation_mm",
        "story13_Y_deformation_mm",
    ]
    data = np.column_stack((t, u[:, -1], b, abs(d).max(axis=1), a, u[:, 12] - u[:, 11]))
    np.savetxt(
        folder / "Response.csv",
        data,
        delimiter=",",
        header=",".join(fields),
        comments="",
        fmt="%.17g",
    )
    if m.event == "Kobe":
        fields = ["time_s"] + [
            f"S{i}_{x}_{q}"
            for q in ("mm", "drift_pct")
            for i in range(1, 26)
            for x in "XY"
        ]
        np.savetxt(
            folder / "Floors.csv",
            np.column_stack((t, u.reshape(len(t), -1), d.reshape(len(t), -1))),
            delimiter=",",
            header=",".join(fields),
            comments="",
            fmt="%.17g",
        )
    return [
        dict(
            story=i + 1,
            **{
                key + ax: float(signed_peaks(arr[:, i])[j])
                for key, arr in (("mm_", u), ("drift_pct_", d))
                for j, ax in enumerate("XY")
            },
        )
        for i in range(25)
    ]


def configuration(links, scale):
    return np.array(
        [r["parameters"]["Cd"] if scale == "source" else CD * scale for r in links],
        dtype=float,
    )


def simulate(folder, layout, m, modal, links):
    samples = min(len(m.x_m_s2), len(m.y_m_s2))
    ag = np.column_stack((m.x_m_s2[:samples], m.y_m_s2[:samples]))
    require(
        np.isfinite(ag).all() and abs((len(ag) - 1) * m.dt_s - m.duration_s) < 1e-8,
        "Motion clock",
    )
    rows = []
    devices = []
    profiles = []
    for scale in (*SCALES, "source") if links else (1.0,):
        cd = configuration(links, scale)
        coarse, _coarse = solve(modal, ag, m.dt_s, cd, 0.0025)
        del _coarse
        fine, res = solve(modal, ag, m.dt_s, cd, 0.00125)
        delta = float(np.max(abs(coarse - fine) / np.maximum(fine, 1e-12)))
        require(delta <= 0.005, f"Refine integration {delta}")
        _, u, d, b, a, f, p, v, e, ext, damping, error = res
        if scale == 1.0:
            profiles = export(folder, m, modal, res)
        for j, r in enumerate(links):
            devices.append(
                {
                    "scale": scale,
                    "tag": r["tag"],
                    "storey": r["storey"],
                    "axis": r["axis"],
                    "bay": r["bay"],
                    "Cd": cd[j],
                    "force_kN": f[j],
                    "piston_mm": 1000 * p[j],
                    "speed_m_s": v[j],
                    "work_kJ": e[j],
                }
            )
        row = {
            "scale": scale,
            "max_force_kN": float(f.max(initial=0)),
            "max_stroke_mm": float(p.max(initial=0) * 1000),
            "speed_m_s": float(v.max(initial=0)),
            "device_kJ": float(e.sum()),
            "input_kJ": ext,
            "modal_kJ": damping,
            "balance_pct": 100 * error,
            "refinement_pct": 100 * delta,
        }
        for j, axis in enumerate("XY"):
            i, k = np.unravel_index(abs(d[:, :, j]).argmax(), d[:, :, j].shape)
            row.update(
                {
                    f"roof_{axis}_mm": float(signed_peaks(u[:, -1])[j]),
                    f"base_{axis}_kN": float(signed_peaks(b)[j]),
                    f"roof_a{axis}_m_s2": float(signed_peaks(a)[j]),
                    f"drift_{axis}_pct": float(d[i, k, j]),
                    f"story_{axis}": int(k + 1),
                }
            )
        rows.append(row)
    if devices:
        csv_table(folder / "Devices.csv", devices)
    csv_table(folder / "Peaks.csv", rows)
    csv_table(folder / "Storeys.csv", profiles)
    return rows


def identity(root, layout, m):
    return {
        "layout": layout,
        "event": m.event,
        "assignment": m.orientation,
        "duration_s": m.duration_s,
        "ends": m.end_times_s
        if isinstance(m.end_times_s, list)
        else list(m.end_times_s),
        "dt_s": m.dt_s,
        "x_sha256": m.x_sha256,
        "y_sha256": m.y_sha256,
        "basis": sha(root / "Bases" / layout / "Basis.json"),
        "kernel": sha(Path(layout_kernel.__file__)),
        "engine": sha(Path(__file__)),
        "sensitivity": m.event in SENSITIVITY,
    }


def validate(folder, expected):
    saved = read(folder / "Complete.json")
    require(
        saved["identity"] == expected,
        "Different model, motion or integration code. Use a new study folder.",
    )
    names = {"History.npz", "Openings.csv", "Response.csv", "Peaks.csv", "Storeys.csv"}
    if expected["layout"] in LINKS:
        names.add("Devices.csv")
    if expected["event"] == "Kobe":
        names.add("Floors.csv")
    require(
        set(saved["artifacts"]) == names
        and all(sha(folder / n) == saved["artifacts"][n] for n in names),
        "Output files differ",
    )
    return saved


def run(root, layout, m, modal, links):
    name = case_id(layout, m)
    folder = root / "Runs" / name
    expected = identity(root, layout, m)
    if folder.exists():
        return validate(folder, expected)
    folder.parent.mkdir(exist_ok=True, parents=True)
    start = time.monotonic()
    tmp = Path(tempfile.mkdtemp(dir=folder.parent, prefix="pending_" + name + "_"))
    rows = simulate(tmp, layout, m, modal, links)
    files = {p.name: sha(p) for p in tmp.iterdir()}
    saved = {
        "identity": expected,
        "rows": rows,
        "artifacts": files,
        "elapsed_s": time.monotonic() - start,
    }
    (tmp / "Complete.json").write_text(json.dumps(saved, allow_nan=False, indent=2))
    os.rename(tmp, folder)
    print(name, round(saved["elapsed_s"], 2), flush=True)
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--records", type=Path, default=DEFAULT_RECORDS)
    parser.add_argument("--layouts", nargs="+", choices=LAYOUTS, default=LAYOUTS)
    parser.add_argument("--kobe-only", action="store_true")
    parser.add_argument(
        "--limit", type=int, help="Stop after this many newly completed cases"
    )
    args = parser.parse_args()
    require(args.limit is None or args.limit > 0, "Positive limit required")
    suite = load_suite(args.records)
    done = 0
    for layout in dict.fromkeys(args.layouts):
        modal, links = basis(args.root, layout)
        for event, assignment in sorted(suite, key=lambda pair: pair[0] != "Kobe"):
            if args.kobe_only and event != "Kobe":
                continue
            m = suite[event, assignment]
            done += int(not (args.root / "Runs" / case_id(layout, m)).exists())
            run(args.root, layout, m, modal, links)
            if args.limit and done >= args.limit:
                return


if __name__ == "__main__":
    main()
