"""Compare a run with beams held by the rigid floor and a run with released beams, up to their last common time.

    python -m docs.validation.20261224_BEAM_AXIAL_RELEASE.compare_beams HELD_RUN RELEASED_RUN OUTPUT_FOLDER

Writes Beam_Release_Comparison.csv and Beam_Release_Comparison.png. The runs must be the same layout, record and settings.
[REF docs/source/components/model/beam_axial_release.py.md]
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

from components.nonlinear_time_history import result_book
from components.nonlinear_time_history.member_histories import SavedHistories

SAME = ("event", "orientation", "limit_state", "level", "dt_s", "hinge_stiffness", "damping_percent", "reinforcement")


def _load(folder):
    card = json.loads((folder / "Inputs.json").read_text(encoding="utf-8"))
    data = folder / card["plan"]["level"] / card["plan"]["orientation"]
    return card, result_book._table(data / "Building_Nonlinear_history.csv"), SavedHistories(data)


def compare(held, released, out):
    runs = [_load(Path(p)) for p in (held, released)]
    plans = [r[0]["plan"] for r in runs]
    different = [k for k in SAME if plans[0].get(k) != plans[1].get(k)]
    if different or runs[0][0]["layout"] != runs[1][0]["layout"]:
        raise ValueError(f"These runs are not comparable: {different or 'layout'}")
    end = min(r[1]["time_s"][-1] for r in runs)
    rows, drift, moment = [], {}, []
    for a in "XY":
        profile = [np.array([abs(t[f"Storey_{k}_drift_{a}"][t["time_s"] <= end + 1e-9]).max() for k in range(1, 26)]) for _, t, _ in runs]
        drift[a] = profile
        rows.append((f"Peak storey drift {a} (%)", *(100 * p.max() for p in profile)))
        rows.append((f"Peak base shear {a} (MN)", *(abs(t[f"base_shear_{a}_kN"][t["time_s"] <= end + 1e-9]).max() / 1000 for _, t, _ in runs)))
        rows.append((f"Peak roof displacement {a} (mm)", *(1000 * abs(t[f"Storey_25_U{a}_m"][t["time_s"] <= end + 1e-9]).max() for _, t, _ in runs)))
    for kind, category in (("beam", "BEAM"), ("column", "COLUMN")):
        for q, text, factor in (("MY", "end moment (kN·m)", 1), ("theta_y", "chord rotation (mrad)", 1000)):
            peaks = []
            for _, _, saved in runs:
                names, channels, data = saved.group(category)
                last = int(np.searchsorted(saved.time, end + 1e-6))
                part = np.array(data[:last][:, :, [channels.index(q + e) for e in ("_I", "_J")]])
                peaks.append(factor * np.abs(part).max(axis=(0, 2)))
            rows.append((f"Largest {kind} {text}", *(p.max() for p in peaks)))
            if (kind, q) == ("beam", "MY"):
                moment = peaks
    out = Path(out)
    with open(out / "Beam_Release_Comparison.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quantity", "held by the rigid floor", "released", "change %", f"both runs to {end:.3f} s"])
        w.writerows([name, f"{a:.4g}", f"{b:.4g}", f"{100 * (b / a - 1):.1f}", ""] for name, a, b in rows)
    _draw(runs, end, drift, moment, out / "Beam_Release_Comparison.png")
    return end, rows, moment


def _draw(runs, end, drift, moment, path):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(9.2, 3.5), dpi=150, facecolor="white", layout="constrained")
    FigureCanvasAgg(fig)
    axes = fig.subplots(1, 3)
    style = (("Held by the rigid floor", "#eb6834"), ("Released", "#2a78d6"))
    storeys = np.arange(1, 26)
    for (label, colour), (_, table, _), k in zip(style, runs, range(2)):
        part = table["time_s"] <= end + 1e-9
        axes[0].plot(table["time_s"][part], 1000 * table["Storey_25_UY_m"][part], color=colour, linewidth=1.8, label=label)
        axes[1].plot(100 * drift["Y"][k], storeys, color=colour, linewidth=1.8)
        value = np.sort(moment[k])[::-1]
        axes[2].plot(100 * np.arange(1, len(value) + 1) / len(value), value, color=colour, linewidth=1.8)
    axes[0].set(xlabel="Time (s)", ylabel="Roof displacement Y (mm)")
    axes[1].set(xlabel="Peak storey drift Y (%)", ylabel="Storey", xlim=(0, None), ylim=(1, 25))
    axes[2].set(xlabel="Share of beam elements (%)", ylabel="Peak end moment above (kN·m)", xlim=(0, 100), ylim=(0, None))
    for ax in axes:
        ax.grid(color="#e1e0d9", linewidth=.6)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=8, colors="#52514e")
    fig.legend(loc="outside upper center", ncols=2, frameon=False, fontsize=9)
    fig.savefig(path)


if __name__ == "__main__":
    last, table, _ = compare(*sys.argv[1:4])
    print(f"to {last:.3f} s")
    for name, a, b in table:
        print(f"{name}: {a:.4g} -> {b:.4g} ({100 * (b / a - 1):+.1f}%)")
