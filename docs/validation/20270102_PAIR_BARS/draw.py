"""Pictures of the changed members for the README: a wall pier beside a door and a beam above the braces, before and after.

    python -B docs/validation/20270102_PAIR_BARS/draw.py
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))


def main():
    import matplotlib

    matplotlib.use("Agg")
    from components.nbc105 import member_details as details
    from components.ui import member_drawings as drawings

    pier = next(m for m in details.members("M5", "Shear wall", 1) if m["member"] == "X12_Z0-2.5_X16-18")
    beam = next(m for m in details.members("M5", "Beam", 13) if m["member"] == "321")
    for member, view, name in ((pier, "Section", "Pier_Section"), (pier, "3D bars", "Pier_3D"), (pier, "Side view", "Pier_Side"), (beam, "Section", "Beam_Section")):
        drawings.figure(member, "M5", view).savefig(HERE / f"{name}.png", dpi=110)


if __name__ == "__main__":
    main()
