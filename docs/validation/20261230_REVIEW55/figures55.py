"""Draw saved-action comparisons. [REF docs/source/docs/validation/20261230_REVIEW55/figures55.py.md]"""

import matplotlib

matplotlib.use("Agg")
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def draw(q):
    navy, teal, red = "#183C53", "#00746C", "#B43E19"
    (q / "art").mkdir(exist_ok=True)
    for tag, filename, pairs in [
        (
            "header",
            "HeaderLevels55",
            [
                ("use", "Saved demand"),
                ("mech_jamb_use", "Jamb at yielding"),
                ("mech_edge_use", "Edge at yielding"),
            ],
        ),
        (
            "walls",
            "WallLevels55",
            [
                ("new_rc_shear", "Recorded RC shear"),
                ("NMV", "Ideal interaction"),
                ("new_plate", "Steel plate"),
            ],
        ),
    ]:
        x = pd.read_csv(q / (filename + ".csv"))
        fig, ax = plt.subplots(figsize=(8.2, 3.15))
        ax.axhline(1, lw=1, ls="--", c="#54545A")
        for (key, title), colour, shape in zip(
            pairs,
            [teal, red, navy] if tag == "header" else [red, navy, teal],
            ["o", "s", "^"],
        ):
            ax.plot(
                x.storey,
                x[key],
                label=title,
                c=colour,
                marker=shape,
                markersize=3.9,
                lw=1.7,
            )
        ax.set_ylim(0, 2.7 if tag == "header" else 1.65)
        ax.set_xticks([1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25])
        ax.set_xlim(0.5, 25.5)
        ax.set_xlabel("Storey", color=navy)
        ax.set_ylabel("Demand / resistance", color=navy)
        ax.grid(axis="y", lw=0.5, color="#D7E0E4")
        ax.set_axisbelow(True)
        ax.tick_params(length=0, colors=navy)
        ax.legend(
            ncol=3,
            loc="lower center",
            bbox_to_anchor=(0.5, 1),
            frameon=False,
            fontsize=10,
        )
        for s in ax.spines.values():
            s.set_visible(False)
        fig.tight_layout(pad=0.6)
        fig.savefig(q / "art" / (tag + ".png"), dpi=200)
        plt.close(fig)


if __name__ == "__main__":
    draw(Path(sys.argv[1]))
