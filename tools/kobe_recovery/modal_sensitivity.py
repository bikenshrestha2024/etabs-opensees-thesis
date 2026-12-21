"""Full-duration reduced M6 Kobe sensitivity. [REF modal_sensitivity.py.md]"""

import argparse
import csv
import json
import re
import time
from pathlib import Path

import numpy as np

from . import inverted_design as design
from . import layout_screen as s
from .layout_screen import require
from .nodal_review import STYLE, link, table

DT = 0.01
N = 4095
STEPS = (0.0025, 0.00125, 0.000625)


def changes(first, second, channels):
    """Signed target minus reference at common 10 ms clocks for each channel."""
    require(
        first.ndim == 2
        and first.shape == second.shape
        and len(first) > 0
        and first.shape[1] == len(channels)
        and len(set(channels)) == len(channels)
        and np.isfinite(first).all()
        and np.isfinite(second).all(),
        "Unmatched or nonfinite channels",
    )
    delta = second - first
    rows = []
    for col, channel in enumerate(channels):
        k = int(abs(delta[:, col]).argmax())
        j = int(abs(second[:, col]).argmax())
        scale = float(abs(first[:, col]).max())
        rows.append(
            {
                "channel": channel,
                "reference_abs_peak": scale,
                "signed_peak": float(second[j, col]),
                "peak_s": j * DT,
                "delta_s": k * DT,
                "reference": float(first[k, col]),
                "target": float(second[k, col]),
                "delta": float(delta[k, col]),
                "relative_pct": 100 * abs(float(delta[k, col])) / scale
                if scale
                else None,
            }
        )
    return rows


def match(row, channels, peak_f):
    for key, observed in (
        ("roof", abs(channels["roof_mm"]).max()),
        ("base", abs(channels["base_kN"]).max()),
        ("drift", abs(channels["drift_pct"]).max()),
        ("force", peak_f.max()),
    ):
        require(
            np.isclose(observed, float(row[key]), rtol=1e-8, atol=1e-9),
            f"Saved {key} mismatch",
        )


def check_reference(source, motion, cd, channels, peak_f, opening_ids):
    with (source / f"Cases_{cd:g}.csv").open(encoding="utf8", newline="") as stream:
        rows = [
            r
            for r in csv.DictReader(stream)
            if r["event"] == "Kobe" and r["axis"] == motion.orientation
        ]
    require(len(rows) == 1 and float(rows[0]["cd"]) == cd, "Missing reference")
    match(rows[0], channels, peak_f)
    if cd == design.COMMON:
        with np.load(source / motion.orientation / "History.npz") as saved:
            require(
                np.array_equal(saved["opening_id"], opening_ids)
                and np.allclose(saved["time_s"], np.arange(N) * DT, rtol=0, atol=1e-10),
                "Different reference grid",
            )
            for key, target in channels.items():
                reference = (
                    saved["floor_mm"][:, -1]
                    if key == "roof_mm"
                    else saved[key].reshape(N, -1)
                )
                require(
                    reference.shape == target.shape
                    and np.allclose(reference, target, rtol=1e-8, atol=1e-7),
                    f"Saved {key} history mismatch",
                )


def solve(modes, ag, cd, step):
    start = time.perf_counter()
    _, res = s.solve(modes, ag, DT, np.full(40, float(cd)), step)
    elapsed = time.perf_counter() - start
    hist, u, d, b, _, f, *_ = res
    q = hist[:, :96]
    channels = {
        "roof_mm": u[:, -1],
        "base_kN": b,
        "drift_pct": d.reshape(N, 50),
        "force_kN": hist[:, 192:],
        "opening_kN": q @ modes["hinge_force"].T + modes["hinge_initial"],
    }
    require(
        all(np.isfinite(v).all() for v in channels.values())
        and np.all(f + 1e-8 >= abs(channels["force_kN"]).max(axis=0)),
        "Invalid histories",
    )
    metrics = {
        "roof_X_mm": float(abs(u[:, -1, 0]).max()),
        "roof_Y_mm": float(abs(u[:, -1, 1]).max()),
        "base_X_kN": float(abs(b[:, 0]).max()),
        "base_Y_kN": float(abs(b[:, 1]).max()),
        "drift_X_pct": float(abs(d[:, :, 0]).max()),
        "drift_Y_pct": float(abs(d[:, :, 1]).max()),
        "peak_force_kN": float(f.max()),
        "energy_error_pct": float(100 * res[-1]),
        "solve_s": elapsed,
    }
    return channels, f, metrics


def audit(home, out):
    root = home / "Layouts_Study/Diagonal/Apex"
    source = root / "M6" / design.folder(design.COMMON)
    doc = design.schedule("M6", home)
    require(doc["nominal"] == design.COMMON, "Unexpected M6 schedule")
    modes, _ = s.basis(root, "M6")
    modes["axial"] = modes["Inverted"]
    openings = modes["opening_id"].tolist()
    require(
        modes["axial"].shape == (40, 96)
        and np.isfinite(modes["axial"]).all()
        and {462, 710}.issubset(openings),
        "Missing projection",
    )
    names = {
        "roof_mm": list("XY"),
        "base_kN": list("XY"),
        "drift_pct": [f"S{i}{a}" for i in range(1, 26) for a in "XY"],
        "force_kN": [r["tag"] for r in doc["links"]],
        "opening_kN": openings,
    }
    motions = [m for m in s.load_suite(s.DEFAULT_RECORDS).values() if m.event == "Kobe"]
    saved = s.read(source / "Report.json")["inputs"]
    require(
        len(motions) == 2
        and {m.orientation for m in motions} == {"XY", "YX"}
        and all(
            m.dt_s == DT
            and m.duration_s == 40.94
            and s.identity(root, "M6", m) in saved
            for m in motions
        ),
        "Kobe source mismatch",
    )
    peaks = []
    comparisons = []
    inputs = [
        source / "Report.json",
        design.study(home, "M6") / "Selected/M6.json",
        *[source / f"Cases_{design.COMMON * factor:g}.csv" for factor in s.SCALES],
        *[source / axis / "History.npz" for axis in ("XY", "YX")],
    ]
    require(s.SCALES == (1.0, 0.85, 1.15), "Unexpected sensitivity factors")
    for m in motions:
        ag = np.column_stack((m.x_m_s2[:N], m.y_m_s2[:N]))
        require(ag.shape == (N, 2) and np.isfinite(ag).all(), "Kobe acceleration")
        nominal = None
        for factor in s.SCALES:
            cd = design.COMMON * factor
            previous = None
            for step in STEPS:
                item = solve(modes, ag, cd, step)
                channels, forces, metrics = item
                if step == 0.00125:
                    check_reference(source, m, cd, channels, forces, openings)
                label = f"{m.orientation}_{cd:g}_{step * 1e6:g}us.npz"
                np.savez(
                    out / label,
                    time_s=np.arange(N) * DT,
                    internal_peak_kN=forces,
                    **channels,
                )
                peaks.append(
                    dict(
                        orientation=m.orientation,
                        cd=cd,
                        step_ms=step * 1000,
                        file=label,
                        **metrics,
                    )
                )
                if previous:
                    compare(
                        comparisons,
                        m.orientation,
                        cd,
                        step,
                        previous,
                        item,
                        names,
                        "step",
                    )
                previous = item
            if factor == 1:
                nominal = item
            else:
                compare(
                    comparisons,
                    m.orientation,
                    cd,
                    step,
                    nominal,
                    item,
                    names,
                    "coefficient",
                )
            print(m.orientation, cd, "complete", flush=True)
    s.csv_table(out / "Peaks.csv", peaks)
    s.csv_table(out / "Differences.csv", comparisons)
    data = {
        "inputs": {str(p.relative_to(home)): s.sha(p) for p in inputs},
        "motions": [s.identity(root, "M6", m) for m in motions],
        "driver_sha256": s.sha(Path(__file__)),
        "participation_pct": modes["pct"].tolist(),
        "channels": names,
        "peaks": peaks,
        "artifacts": {p.name: s.sha(p) for p in sorted(out.iterdir())},
    }
    (out / "Report.json").write_text(
        json.dumps(data, indent=2, allow_nan=False), encoding="utf8"
    )
    return data, comparisons


def compare(rows, axis, cd, step, old, new, names, kind):
    high = np.flatnonzero(
        (np.linalg.norm(old[0]["drift_pct"][:, 24:26], axis=1) >= 0.30)
        & (np.linalg.norm(new[0]["drift_pct"][:, 24:26], axis=1) >= 0.30)
    )
    require(len(high) > 0, "No common higher drift samples")
    for key, ids in names.items():
        for j, row in enumerate(changes(old[0][key], new[0][key], ids)):
            delta = new[0][key][high, j] - old[0][key][high, j]
            index = int(abs(delta).argmax())
            row.update(
                higher_count=len(high),
                higher_delta=float(delta[index]),
                higher_s=int(high[index]) * DT,
            )
            if key == "force_kN":
                row.update(
                    reference_internal_kN=float(old[1][j]),
                    target_internal_kN=float(new[1][j]),
                )
            rows.append(
                {
                    "orientation": axis,
                    "comparison": kind,
                    "cd": cd,
                    "step_ms": 1000 * step,
                    "reference_cd": design.COMMON if kind == "coefficient" else cd,
                    "reference_step_ms": 1000 * step * (2 if kind == "step" else 1),
                    "quantity": key,
                    "reference_internal_kN": None,
                    "target_internal_kN": None,
                }
                | row
            )


def render(name, data, rows):
    def file(path, text):
        return link(name + "/" + path, text)

    summary = []
    for p in data["peaks"]:
        summary.append(
            (
                file(p["file"], p["orientation"]),
                f"{p['cd']:g}",
                f"{p['step_ms']:g}",
                *(
                    f"{p[k]:.6g}"
                    for k in (
                        "roof_X_mm",
                        "roof_Y_mm",
                        "drift_X_pct",
                        "drift_Y_pct",
                        "base_X_kN",
                        "base_Y_kN",
                        "peak_force_kN",
                        "energy_error_pct",
                        "solve_s",
                    )
                ),
            )
        )
    higher = []
    by_kind = {"step": [], "coefficient": []}
    for p in data["peaks"]:
        for kind, body in by_kind.items():
            group = [
                r
                for r in rows
                if r["comparison"] == kind
                and all(r[k] == p[k] for k in ("orientation", "cd", "step_ms"))
            ]
            if not group:
                continue

            def peak(quantity, channel=None, group=group):
                return max(
                    (
                        r
                        for r in group
                        if r["quantity"] == quantity
                        and (channel is None or r["channel"] == channel)
                    ),
                    key=lambda r: abs(r["delta"]),
                )

            leg = peak("force_kN")
            devices = [r for r in group if r["quantity"] == "force_kN"]
            strongest = max(devices, key=lambda r: abs(r["higher_delta"]))
            high_peak = max(
                abs(r["target_internal_kN"] - r["reference_internal_kN"])
                for r in devices
            )
            higher.append(
                (
                    kind,
                    p["orientation"],
                    f"{p['cd']:g}",
                    f"{p['step_ms']:g}",
                    strongest["higher_count"],
                    strongest["channel"],
                    f"{strongest['higher_delta']:+.6g}",
                    f"{strongest['higher_s']:.2f}",
                    *(
                        f"{peak('opening_kN', oid)['higher_delta']:+.6g}"
                        for oid in (462, 710)
                    ),
                    f"{high_peak:.6g}",
                )
            )
            body.append(
                (
                    p["orientation"],
                    f"{p['cd']:g}",
                    f"{group[0]['reference_step_ms']:g} → {p['step_ms']:g}",
                    *(
                        f"{abs(peak(key)['delta']):.5g}"
                        for key in ("roof_mm", "drift_pct", "base_kN")
                    ),
                    leg["channel"],
                    f"{leg['delta']:+.6g}",
                    f"{leg['delta_s']:.2f}",
                    *(f"{peak('opening_kN', oid)['delta']:+.6g}" for oid in (462, 710)),
                    f"{abs(peak('opening_kN')['delta']):.6g}",
                )
            )
    headings = "Kobe|C|Step (ms)|Roof (mm)|Drift (pp)|Base (kN)|Leg|Δ force (kN)|At (s)|Δ 462 (kN)|Δ 710 (kN)|All openings (kN)"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>M6 Kobe · time step and damper coefficient</title><style>{STYLE}</style>
<header><small>M6 · INVERTED V · KOBE XY AND YX · 40.94 s</small><h1>Time step and damper coefficient</h1>
<nav>{file("Differences.csv", "All 194 channels")}{file("Peaks.csv", "Peaks and timings")}{file("Report.json", "Input and result hashes")}{link("#properties", "Coefficient effects")}{link("#peaks", "Responses")}</nav></header>
<main><section><h2>What changes when the step halves?</h2>
<aside>Reduced model with 96 elastic modes and 40 nonlinear dampers. Opening shear uses a linear projection plus gravity. This check cannot establish nonlinear wall or joint behaviour, connection capacity or full-building convergence.</aside>
<p>Each comparison uses 4,095 matched samples at 10 ms. Differences are target minus reference at the same time. Roof, centre drift, base and all openings show the largest absolute differences across the corresponding channels. Drift changes are percentage points (pp). Signed differences identify the worst device and each named opening separately. The time is for that device.</p>
{table(headings, by_kind["step"])}</section>
<section id="properties"><h2>What changes when C varies by 15%?</h2>
<p>Compare each target against C = {design.COMMON:,.0f} kN·(s/m)⁰·⁴ per leg at the same fine step. The ground motion and axial stiffness remain fixed.</p>
{table(headings, by_kind["coefficient"])}</section>
<section id="higher"><h2>Storey 13 at higher drift</h2>
<p>Both histories must reach 0.30% resultant centre drift at storey 13 at the same sample. The table shows signed changes at the largest absolute difference per channel within that subset. The last column separately compares absolute damper peaks over all internal steps for the full record, taking the largest change among 40 devices.</p>
{table("Variable|Kobe|C|Target step (ms)|Samples|Leg|Force change (kN)|At (s)|462 change (kN)|710 change (kN)|Full peak change (kN)", higher)}</section>
<section id="peaks"><h2>Absolute response peaks</h2>
<p>Click the orientation to download signed histories in NumPy format. The force peak includes every internal step. All other response peaks use record times. Base shear is projected on retained modes. Energy error is a percentage of peak input work. Elapsed times include the first solver call and exclude file export.</p>
{table("Kobe|C|ms|Roof X mm|Roof Y mm|Drift X %|Drift Y %|Base X kN|Base Y kN|Force kN|Error %|Seconds", summary)}
<p>{link("https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=88", "NIST time-step guidance")} · {link("https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html", "OpenSeesPy damper law")}</p></section></main></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="Sensitivity")
    name = parser.parse_args().name
    require(
        re.fullmatch(r"Sensitivity(?:_[A-Za-z0-9_-]+)?", name),
        "Use a fresh Sensitivity_name",
    )
    home = Path.cwd()
    out = home / "Joint_Review/Consistency/NodePhases" / name
    html = out.with_suffix(".html")
    require(not html.exists(), "Report already exists")
    out.mkdir()
    data, rows = audit(home, out)
    with html.open("x", encoding="utf8") as stream:
        stream.write(render(name, data, rows))
    print(html)


if __name__ == "__main__":
    main()
