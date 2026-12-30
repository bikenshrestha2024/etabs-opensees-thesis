"""Profiles drawn from saved actions and independent capacity comparisons.
[REF docs/source/docs/validation/20261230_REVIEW56/figures56.py.md]
"""

import sys
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

root = Path(sys.argv[1])
art = root / "art"
art.mkdir(exist_ok=True)
ink = "#18384e"
teal = "#007e78"
red = "#b23b25"
gold = "#b17714"


def start(y):
    fig, ax = plt.subplots(figsize=(10, 3.9), dpi=174)
    fig.subplots_adjust(left=0.093, bottom=0.168, top=0.833, right=0.974)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(ink)
    ax.set_axisbelow(True)
    ax.tick_params(labelsize=11, colors=ink)
    ax.set_ylabel(y, fontsize=12, color=ink)
    ax.grid(axis="y", color="#d3e2e6")
    return fig, ax


def finish(fig, ax, name, label):
    ax.set_xlabel(label, fontsize=12, color=ink)
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0, 1),
        frameon=False,
        fontsize=11,
        ncols=3,
        labelcolor=ink,
        columnspacing=1.4,
    )
    fig.savefig(art / (name + ".png"), facecolor="white")
    plt.close(fig)


a = pd.read_csv(root / "M2Shear56.csv")
fig, ax = start("Shear (MN)")
ax.plot(a.record_s, a.Vrc / 1000, color=ink, lw=1.9, label="RC in saved run")
ax.plot(a.record_s, a.Vplate / 1000, color=teal, lw=1.5, label="Plate in saved run")
for sign in [1, -1]:
    ax.axhline(
        sign * a.cap_kN[0] / 1000,
        color=red,
        ls="--",
        lw=1.5,
        label="M50 RC limit with 160 mm plate" if sign == 1 else None,
    )
idx = a.Vrc.abs().idxmax()
x = a.record_s[idx]
y = a.Vrc[idx] / 1000
ax.scatter(x, y, color=red, zorder=5)
ax.annotate(
    f"{x:.3f} s   {y:.2f} MN",
    (x, y),
    xytext=(x - 2.25, y - 0.2),
    color=red,
    fontsize=11,
    arrowprops={"arrowstyle": "->", "color": red},
)
ax.set(xlim=(a.record_s.min(), a.record_s.max()), ylim=(-14, 13))
finish(fig, ax, "shear", "Loma Prieta XY   /   M2, storey 2   /   Record time (s)")
a = pd.read_csv(root / "ProjectedTransfer56.csv")
f = a[a.basis == "Protected"]
fig, ax = start("Stress ratio")
for key, name, color in [
    ("Elastic", "Linear background stress", ink),
    ("Plastic", "Plastic stress block", teal),
]:
    z = f[f.law == key]
    ax.plot(z.storey, z.control, color=color, marker="o", ms=4, lw=2, label=name)
ax.axhline(1, color=red, ls="--", lw=1.5, label="Reference limit")
ax.set(xticks=[1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25], ylim=(0.43, 1.26))
finish(
    fig, ax, "transfer", "Storey   /   1,920 mm transfer zone at amplified link shear"
)

from confined_frame56 import core, plain

z = pd.read_csv(root / "ConfinedFrame56.csv")
z = z[(z.size_mm == 1400) & (z.hoop_MPa == 550) & (z.pitch_mm == 75)]
fig, ax = start("Compression (MPa)")
x = np.arange(0, 0.01251, 0.00001)
trace = {"eps": x}
for i, color in [(40, ink), (50, teal)]:
    sel = z[z.fco_MPa == i].iloc[0]
    for fn, lin, key in [(plain, "--", "cover"), (core, "-", "core")]:
        y = fn(sel, x)
        assert abs(y[200] - sel[key + "_002_MPa"]) < 1e-6
        trace[key + str(i)] = y
        ax.plot(x * 1e3, y, lin, lw=2, color=color, label=str(i) + " MPa   " + key)
ax.axvline(2.0, color=red, lw=1.5, ls=":")
ax.text(2.15, 86, "ε = 0.002", color=red, fontsize=11)
ax.set(xlim=(0, 12.6), ylim=(-1, 101))
ax.legend(
    loc="lower left",
    bbox_to_anchor=(0, 1),
    frameon=False,
    fontsize=11,
    ncols=4,
    labelcolor=ink,
    columnspacing=1.3,
)
ax.set_xlabel(
    "Compression strain (‰)   /   1,400 mm column, Ø16 hoops at 75 mm",
    fontsize=12,
    color=ink,
)
fig.savefig(art / "cores.png", facecolor="white")
plt.close(fig)
p = root / "Envelopes56.csv"
raw = (
    pd.DataFrame(trace)
    .to_csv(index=False, lineterminator="\n", float_format="%.11g")
    .encode()
)
if p.exists():
    assert raw == p.read_bytes()
else:
    p.write_bytes(raw)
