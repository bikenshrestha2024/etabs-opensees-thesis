"""Try smaller beams for the forces of the solved Trial 1 building, held fixed. No solver runs.

    python -B docs/validation/20261230_FINAL_SIZES/screen_beams.py <outputs folder> <result file> [M0 M5 M6]

``UPPER`` are the beams of storeys 14 to 24. ``FRAME12`` are the wide beams of storey 12, below the outrigger braces. The bars are designed anew for every size.
A smaller beam is softer and takes less moment, so held forces are on the safe side for it. The chosen size is then solved with its own stiffness and weight.
[REF NBC105-2025 Annex A 4.1.1 to 4.1.4, printed pp. 60-65; README.md beside this file]
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "20261230_OUTRIGGER_BEAMS"), str(HERE.parents[2])]
import check_trials as members

UPPER = [(650, 1050), (650, 950), (650, 900), (600, 950), (600, 900), (650, 850), (600, 850), (600, 800), (650, 800), (550, 900)]
FRAME12 = [(0, 0), (950, 1150), (900, 1150), (800, 1150), (650, 1150), (650, 1050)]
STATE = {}


def group(payload, frame):
    if frame["category"] != "BEAM":
        return None
    z = float(payload["nodes"][str(frame["nodes"][0])][2])
    if 55 < z < 96:
        return "UPPER"
    return "FRAME12" if abs(z - 48) < .01 and round(frame["physical_width_m"], 3) > .65 else None


def load(outputs, layout):
    import psutil

    from components.nbc105 import reinforcement_design as rd
    from components.shared.file_hashing import sha256_file

    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    case = Path(outputs) / "OutriggerBeams/T1/Cases" / layout
    payload, sha = json.loads((case / members.MODEL).read_bytes()), sha256_file(case / members.MODEL)
    actions, place, _ = rd.gather(payload, sha, rd.design_folders(case, sha), frame_alone=case)
    actions.pulls, actions.adjacent = {}, {}
    STATE.update(layout=layout, payload=payload, actions=actions, place=place)


def design(job):
    """Bars and uses of one group of beams in one size."""
    from components.nbc105 import reinforcement_design as rd

    name, (width, depth) = job
    payload = STATE["payload"]
    frames = [f if f["category"] != "BEAM" else dict(f, category="OTHER") if group(payload, f) != name else
              dict(f, **({} if not width else dict(physical_width_m=width / 1000, physical_depth_m=depth / 1000))) for f in payload["frames"]]
    rows = rd.design_beams(dict(payload, frames=frames), STATE["actions"], STATE["place"])
    area = lambda bars: bars[0] * 3.14159265 / 4 * bars[1] ** 2
    ratio = lambda r: max(area(r["top"]), area(r["bottom"])) / (r["width_mm"] * r["depth_mm"])
    worst = max(rows, key=lambda r: r["hoops"]["use"])
    bent = max(rows, key=ratio)
    return dict(layout=STATE["layout"], group=name, size=f"{width} x {depth}" if width else "as now", beams=len({r["beam"] for r in rows}),
                without_design=len({r["beam"] for r in rows if r["reason"] or r["use"] > 1.0000001}), reasons=sorted({v for r in rows for v in r["reason"].split(";") if v}),
                most_face_steel_percent=round(100 * ratio(bent), 2), at=f"{bent['beam']} {bent['zone']} {bent['z_m']:g} m", face_bars=[bent["top"], bent["bottom"]],
                hoop_use=round(worst["hoops"]["use"], 3), moment_kNm=round(max(max(r["M_hogging_kNm"], r["M_sagging_kNm"]) for r in rows)),
                steel_t=round(sum((area(r["top"]) + area(r["bottom"])) * r["span_m"] / 3 for r in rows) * 7.85e-6, 1))


def run(outputs, layout):
    jobs = [("UPPER", s) for s in UPPER] + [("FRAME12", s) for s in FRAME12]
    with ProcessPoolExecutor(5, initializer=load, initargs=(outputs, layout)) as pool:
        return list(pool.map(design, jobs))


if __name__ == "__main__":
    rows = run(sys.argv[1], sys.argv[3])
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=1), "utf8")
    for r in rows:
        print(*(r[k] for k in ("layout", "group", "size", "beams", "without_design", "most_face_steel_percent", "at", "face_bars", "hoop_use", "moment_kNm", "steel_t", "reasons")))
