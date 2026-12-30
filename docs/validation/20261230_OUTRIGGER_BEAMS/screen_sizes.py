"""Choose the beam size above the braces: many sizes are designed for the forces of the present M5 building, held fixed. No solver runs.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/screen_sizes.py <outputs folder> <result folder>

The trials are then solved with their own stiffness and weight, so this table only picks the size to try.
[REF NBC105-2025 Annex A 4.1.1 and 4.1.3, printed pp. 60-64; ANSI/AISC 341-22 Table D1.1a and F2.3(b), printed pp. 9.1-17 and 9.1-69; README.md beside this file]
"""
import copy
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
import check_trials as members

TUBES = (406.4, 20), (406.4, 25), (457, 20), (457, 22.2), (508, 18), (508, 22)
SIZES = {(406.4, 20): [(w, h) for h in (1050, 1100, 1150, 1175) for w in (650, 750, 850, 900, 950, 1000)],
         (457, 20): [(w, h) for h in (1150, 1175) for w in (950, 1000, 1050)], (457, 22.2): [(w, h) for h in (1150, 1175) for w in (950, 1050, 1100, 1150)],
         (508, 22): [(w, 1150) for w in (1150, 1200, 1250)]}
WIDTH_LIMIT = 24.6                              # D/t of a highly ductile round tube of A1085, 0.053 E / (Ry Fy)
STATE = {}


def tube(size, length=4.841487374764079):
    """Section, design strengths by IS 800:2007 and expected strengths by AISC 341-22 of one round brace of the project steel."""
    from components.nbc105 import reinforcement_design as rd
    from components.nonlinear_time_history.buckling_braces import round_section

    area, inertia = round_section(*(v / 1000 for v in size))
    frame = dict(properties=dict(A=area, Iy=inertia, Iz=inertia, E=200e6))
    slender = length / math.sqrt(inertia / area)
    lam = slender / math.pi * math.sqrt(rd.BRACE_FY / 2e5)
    phi = .5 * (1 + .34 * (lam - .2) + lam ** 2)                                      # IS 800 curve b
    pull, push = rd.CHS_OVERSTRENGTH * rd.BRACE_FY * 1e3 * area, rd._expected_push(frame, length)
    rise = 3.8 / length
    return dict(tube=f"{size[0]:g} x {size[1]:g}", D_over_t=size[0] / size[1], width_limit=WIDTH_LIMIT, width_ok=size[0] / size[1] <= WIDTH_LIMIT, area_mm2=area * 1e6,
                mass_kg_m=area * 7850, slenderness=slender, design_tension_kN=rd.BRACE_FY * 1e3 * area / 1.1,
                design_compression_kN=min(1, 1 / (phi + math.sqrt(phi ** 2 - lam ** 2))) * rd.BRACE_FY * 1e3 * area / 1.1,
                expected_tension_kN=pull, expected_compression_kN=push, apex_AISC_kN=(pull - .3 * push) * rise, apex_no_credit_kN=pull * rise)


def load(outputs):
    from components.nbc105 import reinforcement_design as rd
    from components.shared.file_hashing import sha256_file

    case = members.cases(Path(outputs))["Present"]
    payload, sha = json.loads((case / members.MODEL).read_bytes()), sha256_file(case / members.MODEL)
    actions, place, _ = rd.gather(payload, sha, rd.design_folders(case, sha))
    actions.adjacent = {}
    apex = set(rd.brace_pulls(payload, place))
    near = {str(z["beam"]) for z in rd.beam_zones(payload, apex) if z.get("apex_node") in apex}
    STATE.update(payload=payload, actions=actions, place=place, apex=apex, near=near)


def design(job):
    """Design the beams above the braces for one size and one apex force."""
    from components.nbc105 import reinforcement_design as rd

    brace, (width, depth), pull = job
    frames = [dict(f, physical_width_m=width / 1000, physical_depth_m=depth / 1000) if f["category"] == "BEAM" and str(f["object"]) in STATE["near"]
              else dict(f, category="OTHER") if f["category"] == "BEAM" else f for f in STATE["payload"]["frames"]]
    actions = copy.copy(STATE["actions"])
    actions.pulls = dict.fromkeys(STATE["apex"], pull)
    rows = rd.design_beams(dict(STATE["payload"], frames=frames), actions, STATE["place"])
    return dict(tube=f"{brace[0]:g} x {brace[1]:g}", width_mm=width, depth_mm=depth, apex_kN=pull, area_m2=width * depth / 1e6, beams=len({r["beam"] for r in rows}),
                beams_over=len({r["beam"] for r in rows if r["use"] > 1.0000001 or r["reason"]}),
                shear_and_torsion_use=max(r["hoops"]["use"] for r in rows), brace_pull_use=max(r.get("brace_pull_use", 0.) for r in rows))


if __name__ == "__main__":
    outputs, target = Path(sys.argv[1]), Path(sys.argv[2])
    tubes = {size: tube(size) for size in TUBES}
    jobs = [(b, s, tubes[b]["apex_AISC_kN"]) for b, sizes in SIZES.items() for s in sizes]
    with ProcessPoolExecutor(8, initializer=load, initargs=(outputs,)) as pool:
        rows = list(pool.map(design, jobs))
    target.mkdir(parents=True, exist_ok=True)
    members.write(target / "Tubes.csv", list(tubes.values()))
    members.write(target / "Size_Screen.csv", rows)
    for r in rows:
        print(r["tube"], r["width_mm"], r["depth_mm"], "over", r["beams_over"], round(r["shear_and_torsion_use"], 3), round(r["brace_pull_use"], 3))
