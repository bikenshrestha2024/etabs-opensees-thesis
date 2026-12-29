"""Isolate existing Preview50 beam actions, without solving or loading an OpenSees model.
[REF tools/preview50_sizing/README.md]
Run once from repository root. Each standalone output is exclusive.
"""

import csv, os, sys, math, json, gzip, gc
from pathlib import Path
import psutil

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for key in [
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
]:
    os.environ[key] = "1"
sys.path.insert(0, str(Path.cwd()))
from tools.preview50_sizing import replay as rp
import numpy as np

if not __debug__:
    raise RuntimeError("Verification assertions required")
dest = Path(__file__).resolve().parent
out = dest.parents[1]
target = {"287": "END", "295": "START", "321": "END", "331": "START"}


def isolate(layout):
    ck, p, a, loc, cages, used = rp.inputs(out, layout)
    old = [
        r for r in rp.read(rp.REPORTS / "REVIEW_35/Inputs.csv") if r["layout"] == layout
    ]
    assert old == used and len(old) == 49
    d = rp.revise(ck, cages, rp.TRIALS["F"], set(a.pulls), "F")
    selected = {(r["beam"], r["zone"]): r for r in d["beams"] if r["beam"] in target}
    assert len(selected) == 12
    apex = {r["apex_node"] for r in d["beams"] if "apex_node" in r}
    cases = []
    for s in ck.rd.beam_zones(p, apex):
        key = str(s["beam"])
        if key not in target:
            continue
        ids = s["segments"]
        L = s["end_m"] - s["start_m"]
        (g,) = a.gravity_shear([loc[i] for i in ids])
        gravity = np.abs(g[:, :, 2] - (g[-1, 1, 4] - g[0, 0, 4]) / L)
        pull = a.pulls.get(s["apex_node"], 0.0)
        if pull:
            assert math.isclose(
                pull,
                1.25
                * 345e3
                * math.pi
                * (0.4064 - 0.02)
                * 0.02
                * 3.8
                / math.hypot(3, 3.8),
            )
        left = s["apex_m"] - s["start_m"] - s["half_width_m"][0]
        right = s["end_m"] - s["apex_m"] - s["half_width_m"][1]
        for zone in ("START", "MIDDLE", "END"):
            r = selected[key, zone]
            assert (
                r["width_mm"] == r["depth_mm"] == 1250
                and r["z_m"] == 51.8
                and r["side"] == [3, 20.0]
            )
            chosen = [i for i, k in enumerate(s["zones"]) if k == zone]
            assert [ids[j] for j in chosen] == r["segments"]
            if zone != target[key]:
                continue
            assert math.isclose(
                (left if zone == "START" else right), 3.0
            ) and math.isclose(L, 6.0)
            assert s["half_width_m"][0 if zone == "START" else 1] == 0.0
            for offset in (0.0, 0.300, 0.650):
                station = (
                    s["start_m"] + offset if zone == "START" else s["end_m"] - offset
                )
                picks = []
                for j in chosen:
                    seg = p["frames"][ids[j]]
                    if seg["start"] - 1e-8 <= station <= seg["end"] + 1e-8:
                        t = (station - seg["start"]) / (seg["end"] - seg["start"])
                        g, e = [v[:, loc[ids[j]], :, :] for v in (a.frame_g, a.frame_e)]
                        u, b = [v[:, 0, :] * (1 - t) + v[:, 1, :] * t for v in (g, e)]
                        assert max(abs(u[:, 0]).max(), abs(b[:, 0]).max()) < 1e-8
                        for sign in [-1, 1]:
                            moment = (u[:, 4] + sign * b[:, 4]) * 1.05
                            torque = np.where(
                                a.signed,
                                abs(u[:, 3] + sign * b[:, 3]),
                                abs(u[:, 3]) + abs(b[:, 3]),
                            )
                            shear = np.where(
                                a.signed,
                                abs(u[:, 2] + sign * b[:, 2]),
                                abs(u[:, 2]) + abs(b[:, 2]),
                            )
                            twist = torque * 2 / 1.7
                            picks.append(
                                np.stack(
                                    [twist + moment, twist - moment, shear, torque],
                                    axis=1,
                                )
                            )
                vals = np.max(picks, axis=0)
                assert vals.shape == (25, 4) and np.isfinite(vals).all()
                for row, combo in zip(vals, a.names, strict=True):
                    cases.append(
                        dict(
                            layout=layout,
                            beam=key,
                            zone=zone,
                            method=rp.label(combo),
                            case=combo,
                            offset_mm=round(offset * 1000),
                            hog_kNm=row[0],
                            sag_kNm=row[1],
                            direct_kN=row[2],
                            T_kNm=row[3],
                            left_m=left,
                            right_m=right,
                            wall_half_m=0,
                            apex_node=s["apex_node"],
                            wall_node=p["frames"][ids[0 if zone == "START" else -1]][
                                "nodes"
                            ][0 if zone == "START" else 1],
                        )
                    )
    assert len(cases) == 300
    return cases


if __name__ == "__main__":
    total = []
    for layout in ["M5", "M6", "M0", "M1", "M2", "M3", "M4"]:
        data = isolate(layout)
        print(layout, len(data), flush=True)
        total.extend(data)
        gc.collect()
    assert len(total) == 2100
    rp.save(dest / "StationActions.csv", total)
