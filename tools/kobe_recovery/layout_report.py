"""Validate all offline screen receipts and publish the comparison and review files.

[REF layout_report.py.md]
"""

import argparse
import csv
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from . import layout_screen as screen
from . import layout_sizing as size
from .layout_screen import csv_table, read, require, sha

DIRECT = Path("M6_Edge_Kobe/Load_Path/Step_Trials/Direct")
STEEL = (0, 20, 0, 56, 36, 112, 72)
CHANNELS = (
    "roof_X_mm",
    "roof_Y_mm",
    "base_X_kN",
    "base_Y_kN",
    "max_abs_drift_X_pct",
    "max_abs_drift_Y_pct",
    "story13_X_deformation_mm",
    "story13_Y_deformation_mm",
)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def shared_grid(path):
    data = np.genfromtxt(path, delimiter=",", names=True, encoding="utf-8-sig")
    times = data["time_s"]
    require(times[0] == 0 and (np.diff(times) > 0).all(), "Duplicate or reversed time")
    mask = (times <= 3.45 + 1e-8) & (abs(times * 100 - np.round(times * 100)) < 1e-6)
    require(
        mask.sum() == 346
        and np.allclose(times[mask], np.arange(346) * 0.01, atol=1e-8, rtol=0),
        "Missing shared clock",
    )
    z = np.column_stack([data[k][mask] for k in CHANNELS])
    require(np.isfinite(z).all(), "Incomplete shared samples")
    return z


def direct_comparison(root, direct):
    comparisons = []
    for axis in ("XY", "YX"):
        measured = direct / "Response_Checkpoints" / f"M6_Kobe_3p45s_{axis}.csv"
        if not measured.is_file():
            continue
        ref = shared_grid(measured)
        trial = shared_grid(root / "Runs" / f"M6_Kobe_{axis}" / "Response.csv")
        for j, channel in enumerate(CHANNELS):
            a, b = ref[:, j], trial[:, j]
            pk = abs(a).max()
            require(pk > 0, "Zero reference peak")
            comparisons.append(
                {
                    "assignment": axis,
                    "channel": channel,
                    "direct_abs": pk,
                    "screen_abs": abs(b).max(),
                    "peak_change_pct": 100 * (abs(b).max() / pk - 1),
                    "max_error_pct": 100 * abs(a - b).max() / pk,
                    "rms_error_pct": 100 * np.linalg.norm(a - b) / np.linalg.norm(a),
                    "source_sha256": sha(measured),
                }
            )
    return comparisons


def opening_audit(root, direct):
    source = direct / "Materials.json"
    if not source.is_file():
        return []
    data = read(source)["tables"]["Openings"]
    byID = {int(r["object"]): r for r in data}
    require(len(data) == len(byID) == 100, "Opening definitions")
    results = []
    for axis in ("XY", "YX"):
        path = root / "Runs" / f"M6_Kobe_{axis}" / "Openings.csv"
        openings = rows(path)
        require(
            len(openings) == 100 and {int(r["opening"]) for r in openings} == set(byID),
            "Opening ids",
        )
        for r in openings:
            t = byID[int(r["opening"])]
            v = float(r["signed_peak_kN"])
            vn = float(t["vn_kN"])
            require(vn > 0 and np.isfinite(v), "Invalid opening reference")
            results.append(
                {
                    "assignment": axis,
                    "object": r["opening"],
                    "story": t["story"],
                    "bay": t["bay"],
                    "peak_kN": v,
                    "at_s": r["time_s"],
                    "vn_proxy_kN": vn,
                    "ratio": abs(v) / vn,
                }
            )
    return sorted(results, key=lambda r: r["ratio"], reverse=True)


def check_photo(root, direct):
    prior = direct.parents[1] / "XBayCheck/Bays/Screen6/Devices.csv"
    if not prior.is_file():
        return None
    base = {
        (r["axis"], float(r["C_scale"]), int(r["tag"])): float(r["force_kN"])
        for r in rows(prior)
        if r["layout"] == "photo"
    }
    fresh = {
        (axis, float(r["scale"]), int(r["tag"])): float(r["force_kN"])
        for axis in ("XY", "YX")
        for r in rows(root / f"Runs/M6_Kobe_{axis}/Devices.csv")
        if r["scale"] != "source"
    }
    require(len(fresh) == 240 and base.keys() == fresh.keys(), "M6 reference tags")
    return max(abs(x - fresh[key]) for key, x in base.items())


def history(path, m):
    table = np.loadtxt(path / "Response.csv", delimiter=",", skiprows=1)
    require(
        table.shape == (min(len(m.x_m_s2), len(m.y_m_s2)), 11)
        and np.isfinite(table).all()
        and np.allclose(table[:, 0], np.arange(len(table)) * m.dt_s, atol=1e-8, rtol=0),
        "Response clock",
    )
    with np.load(path / "History.npz") as h:
        u = h["floor_mm"]
        d = h["drift_pct"]
        require(
            u.shape == d.shape == (len(table), 25, 2)
            and np.allclose(h["time_s"], table[:, 0])
            and np.allclose(38 * d, np.diff(u, axis=1, prepend=0)),
            "Storey drift closure",
        )
        require(
            np.allclose(
                table[:, 1:],
                np.column_stack(
                    (
                        u[:, -1],
                        h["base_kN"],
                        abs(d).max(axis=1),
                        h["roof_abs_acc_m_s2"],
                        u[:, 12] - u[:, 11],
                    )
                ),
            ),
            "Response channels",
        )
    return table


def summarize_devices(layout, links, motions, root):
    trials = []
    limits = []
    for cd in (screen.CD, size.ALTERNATE):
        all_links = []
        for m in motions:
            dest, stamp = size.files(root, layout, m)
            if cd == size.ALTERNATE:
                sweep = size.checked(dest, stamp)
            else:
                dest = root / "Runs" / screen.case_id(layout, m)
                sweep = read(dest / "Complete.json")["rows"]
            key = {
                "layout": layout,
                "event": m.event,
                "assignment": m.orientation,
                "sensitivity": stamp["sensitivity"],
            }
            for r in sweep:
                trials.append(
                    dict(
                        **key,
                        nominal="6283 X13 / 5471 other"
                        if r["scale"] == "source"
                        else cd,
                        **{
                            k: r[k] if k == "scale" else abs(r[k])
                            for k in (
                                "scale",
                                "roof_X_mm",
                                "roof_Y_mm",
                                "drift_X_pct",
                                "drift_Y_pct",
                                "base_X_kN",
                                "base_Y_kN",
                                "max_force_kN",
                                "max_stroke_mm",
                                "device_kJ",
                                "refinement_pct",
                            )
                        },
                    )
                )
            selected = [r for r in rows(dest / "Devices.csv") if r["scale"] != "source"]
            expect = {
                (int(link["tag"]), scale) for link in links for scale in screen.SCALES
            }
            require(
                len(selected) == len(expect)
                and {(int(r["tag"]), float(r["scale"])) for r in selected} == expect
                and all(
                    np.isclose(cd * float(r["scale"]), float(r["Cd"])) for r in selected
                ),
                "Device grid",
            )
            all_links.extend(dict(**key, **r) for r in selected)
        for scope in ("Kobe", "Six", "All"):
            sample = [
                r
                for r in all_links
                if scope == "All"
                or (scope == "Six" and not r["sensitivity"])
                or (scope == "Kobe" and r["event"] == "Kobe")
            ]
            for tag in ["all", *[str(link["tag"]) for link in links]]:
                limits.append(
                    dict(
                        layout=layout,
                        scope=scope,
                        tag=tag,
                        **size.envelope(
                            [r for r in sample if tag == "all" or r["tag"] == tag], cd
                        ),
                    )
                )
    return trials, limits


def output(path, body):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf-8", delete=False
    ) as f:
        f.write(body)
    os.replace(f.name, path)


def replay_summary(root):
    checked = {}
    for layout, count in screen.LINKS.items():
        folder = root / "Replay" / layout
        if not (folder / "Summary.json").is_file():
            continue
        r = read(folder / "Summary.json")
        require(
            r["schema"] == 1
            and r["layout"] == layout
            and r["event"] == "Kobe"
            and r["links"] == count
            and r["Cd"] == screen.CD
            and r["alpha"] == 0.4
            and r["K"] == screen.K
            and sha(folder / "Links.csv") == r["links_sha256"],
            "Changed replay",
        )
        errors = []
        for axis in ("XY", "YX"):
            source = root / f"Runs/{layout}_Kobe_{axis}/Complete.json"
            case = r["cases"][axis]
            require(
                sha(source) == case["receipt_sha256"]
                and read(source)["identity"] == case["identity"],
                "Replay input changed",
            )
            e = case["fine"]["max_force_history_error_pct"]
            require(np.isfinite(e) and e >= 0, "Replay metric")
            errors.append(e)
        checked[layout] = max(errors)
    return checked


def publish(root, records):
    root = Path(root).resolve()
    direct = root.parent / DIRECT
    suite = screen.load_suite(records)
    cases = []
    design = []
    limits = []
    sensitivity = []
    profiles = []
    provenance = []
    for i, layout in enumerate(screen.LAYOUTS):
        modes, links = screen.basis(root, layout)
        manifest = read(root / "Bases" / layout / "Basis.json")
        verified = root.parent / "Edge_Beams/Gravity" / layout / "Verified.json"
        require(
            sha(verified) == manifest["source"]
            and read(verified)["model_sha256"] == manifest["model"],
            "Updated model",
        )
        design.append(
            {
                "layout": layout,
                "modes": 96,
                "period": modes["periods"][0],
                "mass_x": modes["pct"][0],
                "mass_y": modes["pct"][1],
                "devices": len(links),
                "diagonals": STEEL[i],
                "elapsed_s": manifest["elapsed_s"],
                "solver": manifest["solver"],
            }
        )
        for m in suite.values():
            name = screen.case_id(layout, m)
            folder = root / "Runs" / name
            key = {"layout": layout, "event": m.event, "assignment": m.orientation}
            saved = screen.validate(folder, screen.identity(root, layout, m))
            provenance.append(
                dict(**saved["identity"], receipt_sha256=sha(folder / "Complete.json"))
            )
            require(
                [r["scale"] for r in saved["rows"]]
                == ([1.0, 0.85, 1.15, "source"] if links else [1.0]),
                "Missing response trials",
            )
            table = history(folder, m)
            row = saved["rows"][0]
            expected = [
                row[k]
                for k in (
                    "roof_X_mm",
                    "roof_Y_mm",
                    "base_X_kN",
                    "base_Y_kN",
                    "drift_X_pct",
                    "drift_Y_pct",
                    "roof_aX_m_s2",
                    "roof_aY_m_s2",
                )
            ]
            require(
                np.allclose(abs(table[:, 1:9]).max(axis=0), np.abs(expected)),
                "Peak cross-check",
            )
            elevations = rows(folder / "Storeys.csv")
            require(
                [int(p["story"]) for p in elevations] == list(range(1, 26)),
                "Missing storeys",
            )
            profiles.extend(dict(**key, **p) for p in elevations)
            cases.append(
                dict(
                    **key,
                    id=name,
                    sensitivity=m.event in screen.SENSITIVITY,
                    duration=m.duration_s,
                    elapsed_s=saved["elapsed_s"],
                    **row,
                )
            )
            # File URLs cannot fetch local CSV files in Chromium. A local script
            # carries plotting data only. CSV exports preserve full precision.
            output(
                root / "Plots" / (name + ".js"),
                "drawCase("
                + json.dumps(name)
                + ","
                + json.dumps(
                    table.round(8).tolist(), allow_nan=False, separators=(",", ":")
                )
                + ","
                + json.dumps(elevations)
                + ");",
            )
        if links:
            trials, screened = summarize_devices(layout, links, suite.values(), root)
            limits.extend(screened)
            sensitivity.extend(trials)
    require(
        len(cases) == 112 and len(profiles) == 2800 and len(sensitivity) == 336,
        "Suite cardinality",
    )
    direct_check = direct_comparison(root, direct)
    openings = opening_audit(root, direct)
    photo = check_photo(root, direct)
    mesh = False
    if (
        root.name == "Layouts_Study"
        and (root.parent / "Core_Slab_Convergence.csv").is_file()
        and (root.parent / "M6_Edge_Kobe/Load_Path/Refinement_473.csv").is_file()
        and len(direct_check) == 16
    ):
        from .layout_mesh_view import publish as mesh_page

        mesh_page(root)
        mesh = True
    damping = []
    if len(direct_check) == 16 and all(
        (direct / axis / "Native_Assembly_And_Gravity.json").is_file()
        for axis in ("XY", "YX")
    ):
        from .layout_damping import audit

        damping = audit(root, records)
    summary = {
        "mesh": mesh,
        "damping": damping,
        "cases": cases,
        "design": design,
        "limits": [q for q in limits if q["tag"] == "all"],
        "checks": direct_check,
        "openings": [o for o in openings if o["ratio"] >= 1],
        "opening_count": len(openings),
        "photo": photo,
        "links": direct.is_dir(),
        "replays": replay_summary(root),
    }
    for name, table in (
        ("Signed_peaks", cases),
        ("Storeys", profiles),
        ("Models", design),
        ("Sizing", limits),
        ("Sensitivity", sensitivity),
        ("Native_check", direct_check),
        ("Opening_check", openings),
        ("Sources", provenance),
    ):
        if table:
            csv_table(root / (name + ".csv"), table)
    output(root / "Summary.json", json.dumps(summary, allow_nan=False, indent=2))
    template = Path(__file__).with_name("layouts.html").read_text(encoding="utf-8")
    output(
        root / "Comparison.html",
        template.replace(
            "__STUDY__", json.dumps(summary, allow_nan=False).replace("<", "\\u003c")
        ),
    )
    print(
        len(cases),
        "screens including",
        sum(r["event"] == "Kobe" for r in cases),
        "Kobe. Direct channels",
        len(direct_check),
        "Opening reviews",
        len(summary["openings"]),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=screen.ROOT)
    parser.add_argument("--records", type=Path, default=screen.DEFAULT_RECORDS)
    args = parser.parse_args()
    publish(args.root, args.records)


if __name__ == "__main__":
    main()
