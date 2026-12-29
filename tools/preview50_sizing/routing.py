"""Isolated Trial F detailing study. No solver or model changes.
[REF tools/preview50_sizing/README.md]
"""

import argparse
import gzip
import json
import math
from pathlib import Path

from . import replay
from .replay import require, read, sha, save

PROFILES = ("G36", "H36")
SECONDARY = {"269", "341"}


def variant(ck, detail, profile):
    """Use the same depth as the crossing 1250 mm receiver, with two steel options."""
    require(profile in PROFILES, "Unknown alternative")
    targets = [r for r in detail["beams"] if r["beam"] in SECONDARY]
    require(
        len(targets) == 4
        and {(r["beam"], r["zone"]) for r in targets}
        == {(b, z) for b in SECONDARY for z in ("START", "END")},
        "Secondary inventory",
    )
    for r in targets:
        nt = 4 if r["zone"] == "START" else 5
        require(
            r["top"] == [nt, 40, 1]
            and r["bottom"] == [4, 40, 1]
            and (r["width_mm"], r["depth_mm"], r["inward_mm"]) == (900, 1150, 0),
            "Secondary section changed",
        )
        replay.change(ck.rc, r, nt if profile == "G36" else 4, 4, 40, 900, 1250)
    return detail


def compare(out, destination, layout):
    """Check one fresh set of fixed actions against the frozen Review 35 sources."""
    replay.guard()
    require(
        not destination.exists() and layout in {f"M{i}" for i in range(7)},
        "Use a new comparison",
    )
    source = replay.REPORTS / "REVIEW_35/Inputs.csv"
    old = [r for r in read(source) if r["layout"] == layout]
    require(len(old) == 49, "Baseline source count")
    replay.evaluate(out, layout, destination, PROFILES)
    require(read(destination / "Inputs.csv") == old, "Force input changed")
    for receipt in read(destination / "Done.csv"):
        require(
            sha(destination / receipt["file"]) == receipt["sha256"], "Digest mismatch"
        )


def local_ends(out, layout):
    """Recover four specific beam end checks that the global maxima can hide."""
    ck, p, a, loc, source, used = replay.inputs(out, layout)
    baseline = [
        r
        for r in read(replay.REPORTS / "REVIEW_35/Inputs.csv")
        if r["layout"] == layout
    ]
    require(len(baseline) == 49 and used == baseline, "Force set")
    result = []
    for profile in ("F", *PROFILES):
        detail = replay.revise(ck, source, replay.TRIALS["F"], set(a.pulls), "F")
        if profile != "F":
            variant(ck, detail, profile)
        beams, _ = ck.beams(p, a, loc, detail)
        for b, r in zip(beams, detail["beams"], strict=True):
            if r["beam"] not in SECONDARY:
                continue
            require(
                (r["beam"], r["zone"]) == (b["beam"], b["zone"]), "Beam end identity"
            )
            result.append(
                dict(
                    layout=layout,
                    trial=profile,
                    beam=r["beam"],
                    zone=r["zone"],
                    depth_mm=r["depth_mm"],
                    top_n=r["top"][0],
                    bottom_n=r["bottom"][0],
                    flexure=b["moment_use"],
                    critical=b["critical_flex"],
                    V_kN=b["V_kN"],
                    T_kNm=b["T_kNm"],
                    stress=b["tau_MPa"] / 4,
                    links=b["links"],
                    outer=b["outer"],
                    spacing=b["pitch_use"],
                    release="HELD",
                )
            )
    require(
        len(result) == 12
        and all(
            math.isfinite(r[k]) and 0 <= r[k]
            for r in result
            for k in ("flexure", "stress", "links", "outer", "spacing")
        ),
        "Check local limits",
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("layout", choices=[f"M{i}" for i in range(7)])
    args = parser.parse_args()
    compare(replay.ROOT.parent / "outputs", args.output, args.layout)
