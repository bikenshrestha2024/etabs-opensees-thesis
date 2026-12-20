"""Read-only monitor of the independent M6 fitted-wall pilots. See m6_fitted_tab.py.md."""

import csv
import hashlib
import json
import math
import os
import time
from pathlib import Path

if __package__:
    from .m6_fitted_review import stopped
else:
    from m6_fitted_review import stopped

TARGET = 40.94
WEEK_COST = 2 * 7 * 8 * 3600 / (14 * round(TARGET / 0.01))
TAIL = 32768
BAD = (
    OSError,
    ValueError,
    TypeError,
    AttributeError,
    KeyError,
    IndexError,
    OverflowError,
    csv.Error,
    RecursionError,
)
FINISH = "FULL SOLVER COMPLETE"
CUBE = ("Cube", "CubeHalf")
SENSITIVITY = ("Primary", "Half")
LABELS = {
    "Cube": "Cube \u00b7 10 ms",
    "CubeHalf": "Cube half \u00b7 5 ms",
    "Primary": "45 MPa sensitivity \u00b7 10 ms",
    "Half": "45 MPa sensitivity \u00b7 5 ms",
}


def _variants(root):
    """Prefer the cube-grade trial when present. Keep the earlier folder order otherwise."""
    return CUBE + SENSITIVITY if (Path(root) / "Cube").is_dir() else SENSITIVITY + CUBE


def _number(x):
    val = float(x)
    if not math.isfinite(val) or isinstance(x, bool):
        raise ValueError("Invalid number")
    return val


def _drifts(file, t, building):
    """Use at most 32 KiB of the current history and require a whole, matched floor set."""
    with file.open("rb") as f:
        header = f.readline(4096)
        if f.seek(0, 2) > len(header) + TAIL:
            f.seek(-TAIL, 2)
            f.readline(TAIL)
        else:
            f.seek(len(header))
        lines = f.read(TAIL).decode().splitlines(keepends=True)
    data = csv.DictReader(
        [header.decode("utf-8-sig")] + [s for s in lines if s.endswith("\n")]
    )
    rows = [r for r in data if abs(_number(r["time_s"]) - t) < 1e-9]
    if len(rows) != 25 or {int(r["storey"]) for r in rows} != set(range(1, 26)):
        raise ValueError("Incomplete storey sample")
    vals, levels = [], []
    for axis in "XY":
        key = "drift_" + axis
        r = max(rows, key=lambda row: abs(_number(row[key])))
        value = _number(r[key])
        if not math.isclose(abs(value), _number(building["max_" + key]), abs_tol=1e-12):
            raise ValueError("Drift differs from building receipt")
        vals.append(100 * value)
        levels.append(int(r["storey"]))
    return vals, levels


def _receipt(folder, axis, variant, now):
    with (folder / "Progress.json").open("rb") as stream:
        age = max(0, now - os.fstat(stream.fileno()).st_mtime)
        p = json.load(stream)
    status = p["status"]
    if p["layout"] != "M6" or p["orientation"] != axis:
        raise ValueError("Different run")
    if status in ("ASSEMBLY", "GRAVITY", "INTERRUPTED", "FAILED"):
        return {"status": status, "age_s": age}
    t = _number(p["accepted_s"])
    if (
        status not in ("DYNAMIC", FINISH, "BOUNDED SOLVER COMPLETE")
        or p.get("failure")
        or not 0 < t <= TARGET + 1e-9
        or p["target_s"] != TARGET
        or (
            status == FINISH
            and (abs(t - TARGET) > 1e-9 or p["full_record"] is not True)
        )
    ):
        raise ValueError("Invalid clock")
    raw = (folder / "Trial.json").read_bytes()
    trial = json.loads(raw)
    s = p["scope"]
    if not (
        s["layout"] == trial["scope"] == "M6"
        and s["orientation"] == axis
        and s["motion"]["event"] == "Kobe"
        and s["motion"]["runtime_duration_s"] == TARGET
        and s["wall_control"] == trial["trial_type"] == "FITTED_WALL_RESEARCH"
        and s["wall_card_sha256"] == trial["assignment"]
        and s["fitted_trial_sha256"] == hashlib.sha256(raw).hexdigest()
        and trial["dt_s"] == (0.005 if variant.endswith("Half") else 0.01)
        and trial["test"] == "NormDispAndUnbalance"
        and len(s["physical_supports"]) == 32
        and len(s["active_fvd_tags"]) == 40
        and s["header_attachment"] == "SHARED_NODES"
        and len(trial["coupons"]) == 16
    ):
        raise ValueError("Unmatched fitted-wall receipt")
    coupon = trial["coupons"][0]
    if (
        coupon["axis"] != 0
        or coupon["target_mpa"] != (36 if variant in CUBE else 45)
        or not isinstance(coupon["args_kPa"], list)
        or len(coupon["args_kPa"]) != 8
        or any(_number(x) <= 0 for x in coupon["args_kPa"])
        or _number(coupon["peak_strain"]) <= 0
        or _number(coupon["peak_mpa"]) <= 0
    ):
        raise ValueError("Invalid web coupon")
    if variant in CUBE:
        web = trial["wall_concrete"]
        args = coupon["args_kPa"]
        if not (
            trial["cylinder_factor"] == 0.8
            and web["fpcc"] == -36
            and web["epcc"] == -0.002
            and coupon["target_strain"] == 0.002
            and math.isclose(_number(web["Ec"]) * 1000, _number(args[0]))
            and math.isclose(_number(web["ft"]) * 1000, _number(args[2]))
        ):
            raise ValueError("Cube-grade web and measured coupon do not match")
    elif trial.get("cylinder_factor") is not None:
        raise ValueError("Unexpected cylinder conversion for the 45 MPa sensitivity")
    b = p["building"]
    elapsed = _number(p["elapsed_dynamic_s"])
    n = p["failed_attempts"]
    force, moment = (
        _number(p["gauge"]["ASSEMBLED_EQUILIBRIUM/0/max_" + q])
        for q in ("force_kN", "moment_kNm")
    )
    if (
        abs(_number(b["time_s"]) - t) > 1e-9
        or min(force, moment) < 0
        or elapsed <= 0
        or type(n) is not int
        or n < 0
    ):
        raise ValueError("Inconsistent sample")
    try:
        drifts, levels = _drifts(folder / "Storey_Centre_History.csv", t, b)
    except BAD:
        drifts, levels = [None, None], [None, None]
    return {
        "status": status,
        "time_s": t,
        "age_s": age,
        "elapsed_s": elapsed,
        "cost": _number(0.01 * elapsed / t),
        "retries": n,
        "force_kN": force,
        "moment_kNm": moment,
        "drift_pct": drifts,
        "storeys": levels,
        "coupon": coupon,
        "roof_mm": [_number(1000 * _number(b["roof_" + i + "_m"])) for i in "XY"],
        "base_kN": [_number(b["base_F" + i + "_kN"]) for i in "xy"],
    }


def snapshot(root, axis, *, variant=None, now=None):
    """Never substitute another orientation, step size or pilot when data are missing."""
    if variant is None:
        variant = _variants(root)[0]
    if axis not in ("XY", "YX") or variant not in LABELS:
        raise ValueError("Unknown fitted run")
    folder = Path(root) / variant / axis
    try:
        if not (folder / "Progress.json").exists():
            return {"status": "Pending"}
        row = _receipt(folder, axis, variant, time.time() if now is None else now)
        if row["status"] == "DYNAMIC" and stopped(folder):
            row["status"] = "Stopped · partial"
        elif (
            variant in SENSITIVITY
            and row["status"] in ("DYNAMIC", "INTERRUPTED", "BOUNDED SOLVER COMPLETE")
            and (Path(root) / "SensitivityStopped.json").is_file()
        ):
            row["status"] = "Partial"
        return row
    except BAD:
        return {"status": "Check receipt"}


def _display(p):
    status = {FINISH: "Solver complete", "BOUNDED SOLVER COMPLETE": "Partial run"}.get(
        p["status"], p["status"]
    )
    if p.get("age_s", 0) > 90 and status in ("ASSEMBLY", "GRAVITY", "DYNAMIC"):
        status = "No fresh update"
    if "time_s" not in p:
        return (status, *["—"] * 6), ("—",) * 6
    seconds = int(p["elapsed_s"])
    elapsed = f"{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}"
    progress = (
        status,
        f"{p['time_s']:.6f}",
        elapsed,
        f"{p['cost']:.2f}",
        p["retries"],
        f"{p['force_kN']:.3g}",
        f"{p['moment_kNm']:.3g}",
    )
    response = (
        *(f"{x:+,.3f}" for x in p["roof_mm"]),
        *(
            f"{v:+.5f} · L{i}" if v is not None else "—"
            for v, i in zip(p["drift_pct"], p["storeys"], strict=True)
        ),
        *(f"{x:+,.2f}" for x in p["base_kN"]),
    )
    return progress, response


def fitted_tab(tabs, root):
    """Add the independent, read-only pilot as the first page of the direct monitor."""
    from tkinter import ttk

    body = ttk.Frame(tabs, padding=10)
    tabs.add(body, text="  M6   ·   Fitted walls  ")
    head = ttk.Frame(body)
    head.pack(fill="x", pady=(0, 6))
    ttk.Label(
        head,
        text="Kobe  ·  M6 fitted walls  ·  40.94 s per orientation",
        font=("Segoe UI", 12, "bold"),
    ).pack(side="left")
    variants = _variants(root)
    mode = ttk.Combobox(
        head, values=tuple(LABELS[v] for v in variants), state="readonly", width=27
    )
    mode.current(0)
    mode.pack(side="right")

    def table(columns, widths):
        grid = ttk.Treeview(body, columns=columns, show="headings", height=2)
        for name, width in zip(columns, widths, strict=True):
            grid.heading(name, text=name)
            grid.column(name, width=width, anchor="center")
        grid.tag_configure("band", background="#e1f5f1")
        grid.insert("", "end", iid="XY", tags=("band",))
        grid.insert("", "end", iid="YX")
        grid.pack(fill="x")
        return grid

    def note(text="", color="#21415b"):
        label = ttk.Label(body, text=text, wraplength=870, foreground=color)
        label.pack(anchor="w", pady=4)
        return label

    clocks = table(
        (
            "Axes",
            "Last status",
            "Accepted s",
            "Elapsed h:mm:ss",
            "s / 10 ms",
            "Retries",
            "Residual kN",
            "Residual kN·m",
        ),
        (50, 147, 100, 135, 91, 68, 128, 140),
    )
    note(
        "Dynamic time and retries through each accepted step. Residuals are the largest absolute free-equation components at that step."
    )
    readings = table(
        (
            "Axes",
            "Roof X · mm",
            "Roof Y · mm",
            "Drift X · %",
            "Drift Y · %",
            "Base X · kN",
            "Base Y · kN",
        ),
        (50, 120, 120, 155, 155, 130, 130),
    )
    note(
        "Signed values at the times above. Drift shows the storey with the largest absolute centre drift per axis. A dash means the matching sample is unavailable."
    )
    card = note(color="#096358")
    basis = note(color="#91430d")
    note(
        f"One-week budget for M0–M6 and both Kobe orientations · 2 workers × 8 h/day × 7 days allows {WEEK_COST:.2f} s per 10 ms per worker, before setup and validation. Early averages cannot predict later retries."
    )

    def update(event=None):
        mode_name = variants[mode.current()]
        if mode_name in CUBE:
            summary = "M45 cube × 0.80 gives an assumed 36 MPa cylinder. IS 456 §6.2.2 gives 4.70 MPa in flexure. The web uses fib mean direct tension."
        else:
            summary = "Earlier sensitivity only. The web peak was 45 MPa and the confinement basis was 36 MPa."
        basis.configure(
            text=summary
            + " Confirm strength, joint balance and step refinement before comparing layouts."
        )
        rows = [snapshot(root, axis, variant=mode_name) for axis in ("XY", "YX")]
        for axis, p in zip(("XY", "YX"), rows, strict=True):
            progress, response = _display(p)
            clocks.item(axis, values=(axis, *progress))
            readings.item(axis, values=(axis, *response))
        coupons = [p["coupon"] for p in rows if "coupon" in p]
        text = "Awaiting fitted web data from the matching trial."
        if coupons:
            c = coupons[0]
            E, _, ft, fc, *_ = map(float, c["args_kPa"])
            text = (
                f"Web coupon  ·  E {E / 1000:,.1f} MPa  ·  tension {ft / 1000:.3f} MPa  ·  compression threshold {fc / 1000:.3f} MPa  ·  "
                f"peak {float(c['peak_mpa']):.3f} MPa at strain {float(c['peak_strain']):.6f}"
            )
            if any(c["args_kPa"] != v["args_kPa"] for v in coupons):
                text = "XY and YX use different web cards. Check the trial files before any comparison."
        card.configure(text=text)

    def refresh():
        update()
        body.after(5000, refresh)

    mode.bind("<<ComboboxSelected>>", update)
    refresh()
    return body
