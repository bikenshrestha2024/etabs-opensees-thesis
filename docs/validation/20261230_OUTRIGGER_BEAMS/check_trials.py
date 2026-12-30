"""Check every member of the present M5 building and of both trials under gravity, ESM and MRSM. It reads saved forces.
Only the frame alone under 25 % of the base shear is solved here, as NBC 105 asks for a dual system.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/check_trials.py <outputs folder> <result folder>

[REF NBC105-2025 Annex A 4, printed pp. 60-74, and Annex B 6, printed pp. 93-94; ANSI/AISC 341-22 F2.3(b), printed p. 9.1-69; README.md beside this file]
"""
import csv
import gzip
import itertools
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
MODEL = "OpenSees_Complete_Model_Data_V118.json"
SHARE = .3                                              # of the expected compression strength, AISC 341-22 F2.3
LEVELS = {51.8: 13, 99.6: 25}
CAGES = "Study33/Cages/M5/FrameSections.json.gz"         # column bars of the present building
DIAGONALS = ROOT / "docs/validation/20261229_REVIEW40/Frames/Tables/WallAndHeader.json"


KINDS = "beams columns joints walls coupling_beams braces columns_present_bars coupling_beams_present_bars".split()


def cases(outputs):
    return {"Present": outputs / "Study40/Lower5/Cases/M5", "T1": outputs / "OutriggerBeams/T1/Cases/M5", "T2": outputs / "OutriggerBeams/T2/Cases/M5",
            "Codex_A": outputs / "Study46/BuildPair/EA/A/Cases/M5", "Codex_B": outputs / "Study46/BuildPair/EA/B/Cases/M5"}


def held_columns(payload, actions, place, cages):
    """Bending with axial force of each column with the bars it has now. [REF NBC105-2025 Annex A 4.2, printed p. 65]"""
    import numpy as np
    from types import SimpleNamespace
    from components.nbc105 import rc_section_design as rc

    curves, out = {}, []
    for row in cages:
        bars = [(row["size_mm"] / 2 + y, rc.bar_area(d)) for _, y, d in row["section_bar_centres_mm"]]
        if row["cage"] not in curves:
            curves[row["cage"]] = SimpleNamespace(area=row["steel_mm2"], curve=rc.interaction(row["size_mm"], row["size_mm"], bars, 45., 550.))
        cage, at, worst = curves[row["cage"]], place[row["segment"]], (0., "")
        for k, name in enumerate(actions.names):
            signs = np.array([(-1,) * 3, (1,) * 3] if actions.signed[k] else list(itertools.product((-1, 1), repeat=3)))
            force = actions.frame_g[k, at][:, None, [0, 4, 5]] + actions.frame_e[k, at][:, None, [0, 4, 5]] * signs
            use = rc.column_use(cage, -force[..., 0], force[..., 1], force[..., 2], size=row["size_mm"], edge=56, fck=45, fy=550,
                                height_mm=1e3 * payload["frames"][row["segment"]]["length"], curve=cage.curve)
            worst = max(worst, (float(use.max()), name))
        out.append(dict(column=row["column"], storey=row["storey"], cage=row["cage"], use=worst[0], case=worst[1], reason="" if worst[0] <= 1 else "PRESENT_BARS_TOO_SMALL"))
    return out


def diagonal_use(shear, moment, axial, angle, area, span=2.):
    """Force of the diagonal bars over their design strength. The larger of V and 2M/L is taken. [REF NBC105-2025 Annex A 5.5, printed pp. 78-80]"""
    return (max(abs(shear), 2 * abs(moment) / span) / math.sin(angle) + abs(axial) / math.cos(angle)) * 1000 / (1.74 * 550 * area)


def held_coupling_beams(actions, bars):
    """Coupling beams with the diagonals they have now, with the signs of each load case kept where the method keeps them."""
    out = []
    for i, wall in enumerate(actions.walls):
        if wall["kind"] != "COUPLING_BEAM":
            continue
        row = bars[wall["member"]]
        angle, worst = math.radians(row["diagonal_angle_deg"]), (0., "")
        for (k, name), face in itertools.product(enumerate(actions.names), range(2)):
            g, e = actions.wall_g[k, i, face], actions.wall_e[k, i, face]
            for total in ([abs(g) + abs(e)] if name.startswith("MRSM") else [g + e, g - e]):
                worst = max(worst, (float(diagonal_use(total[1], total[4], total[0], angle, row["diagonal_provided_mm2"])), name))
        out.append(dict(beam=wall["member"], z_m=float(wall["z_low_m"]), use=worst[0], case=worst[1], reason="" if worst[0] <= 1 else "PRESENT_DIAGONALS_TOO_SMALL"))
    return out


def members(name, case, share, outputs):
    """All members designed for the saved forces, with the brace pull that leaves ``share`` in the pushed brace."""
    sys.path.insert(0, str(ROOT))
    from components.nbc105 import reinforcement_design as rd
    from components.shared.file_hashing import sha256_file

    payload, sha = json.loads((case / MODEL).read_bytes()), sha256_file(case / MODEL)
    folders = rd.design_folders(case, sha)
    actions, place, quarter = rd.gather(payload, sha, folders, frame_alone=case)         # the frame alone under 25 % of the base shear is solved here
    actions.pulls = rd.brace_pulls(payload, place, residual=share)
    if share:                                           # NBC load combinations as they are. The second view keeps the 2.75 of Annex B 6.2 for steel frames
        actions.adjacent = {}
    beams = rd.design_beams(payload, actions, place)
    for row in beams:
        if "brace_pull_basis" in row:
            row["brace_pull_basis"] = "EXPECTED_TENSION_LESS_0.3_EXPECTED_COMPRESSION" if share else "EXPECTED_TENSION_ZERO_COMPRESSION"
    columns, joints = rd.design_columns(payload, actions, place, beams)
    walls = rd.design_walls(actions)
    held = json.loads(DIAGONALS.read_bytes())["coupling_beams"]
    apex = set(actions.pulls)
    clear = {str(z["beam"]): z["end_m"] - z["start_m"] - sum(h or 0 for h in z["half_width_m"]) for z in rd.beam_zones(payload, apex) if z.get("apex_node") in apex}
    cages = json.loads(gzip.decompress((outputs / CAGES).read_bytes()))["columns"]
    return dict(name=name, share=share, model_sha256=sha, cases=len(folders), pull_kN=max(actions.pulls.values()), frame_alone=quarter, clear_spans_m=clear, beams=beams, columns=columns, joints=joints,
                walls=walls, coupling_beams=rd.design_coupling_beams(actions, walls), braces=rd.design_braces(payload, actions, place),
                columns_present_bars=held_columns(payload, actions, place, cages) if share else [],
                coupling_beams_present_bars=held_coupling_beams(actions, {r["beam"]: r for r in held}) if share else [])


def softest(rows, state, axis):
    """Smallest storey stiffness over the storey above and over the mean of the three above, NBC 105:2025 §5.4.1.2, p. 33."""
    from components.nbc105 import sizing_schedule

    storeys, out = sizing_schedule.centered_stiffness(rows, state, axis), {}
    for test in ("adjacent", "three"):
        lowest = min((r for r in storeys if r[test] is not None), key=lambda r: r[test])
        out.update({f"stiffness_{test}_{axis}": lowest[test], f"stiffness_{test}_storey_{axis}": lowest["storey"]})
    return out


def response(name, case, state="ULS"):
    """Weight, periods, base shears, drifts and storey stiffness from the closed runs of one building. Refuses a building without 32 supports or without 90 % mass."""
    run = max(p for p in (case / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks").iterdir() if (p / f"DRIFT_{state}/ESM_Drift_and_PDelta.json").is_file())
    read = lambda pattern: json.loads(max(case.glob(pattern)).read_bytes())
    gravity, modal = read("02_GRAVITY/**/Direct_OpenSees_Gravity_Summary.json"), read(f"04_MODAL/RUNS/{state}/*/02_RESULTS/NBC105_Modal_V111.json")
    drift, spectrum = json.loads((run / f"DRIFT_{state}/ESM_Drift_and_PDelta.json").read_bytes()), read(f"05_MRSM/RUNS/{state}/*/02_RESULTS/MRSM_Results_V132.json")
    if gravity["support_count"] != 32 or min(modal[f"cumulative_U{a}_percent"] for a in "XY") < 90:
        raise ValueError(f"{name}: not 32 supports, or the modes hold less than 90 % of the mass.")
    with (run / f"DRIFT_{state}/ESM_Drift_and_PDelta.csv").open(encoding="utf-8", newline="") as f:
        table = list(csv.DictReader(f))
    row = dict(trial=name, state=state, load_kN=gravity["applied_downward_load_kN"], reaction_kN=gravity["total_vertical_reaction_kN"], T1_s=modal["rows"][0]["period_s"])
    for a in "XY":
        cases = {k: v for k, v in spectrum.items() if k.startswith(a)}
        peak, storey = max((s["design_drift_ratio"], s["story_number"]) for v in cases.values() for s in v["stories"])
        row.update({f"mass_{a}_pct": modal[f"cumulative_U{a}_percent"], f"rayleigh_{a}_s": drift["esm_axes"][a]["rayleigh_s"],
                    f"ESM_shear_{a}_kN": drift["esm_axes"][a]["base_shear_kN"], f"MRSM_shear_{a}_kN": cases[a + "_E0"]["scaled_modal_base_shear_kN"],
                    f"ESM_drift_{a}": drift["summary"][a]["design_drift"], f"MRSM_drift_{a}": peak, f"MRSM_storey_{a}": storey,
                    f"theta_{a}": drift["summary"][a]["theta_max"], f"drift_limit_{a}": drift["summary"][a]["limit"], **softest(table, state, a)})
    return row


def summary(result):
    """Largest use and the members that are over, for each kind."""
    out = []
    for kind in KINDS:
        rows = result.get(kind)
        if not rows:
            continue
        value = lambda r: float(r.get("use") or r.get("governing_use") or 0.)
        over = [r for r in rows if r.get("reason")]
        out.append(dict(trial=result["name"], share_after_buckling=result["share"], kind=kind, checked=len(rows), largest_use=max(map(value, rows)),
                        over=len(over), reasons="; ".join(sorted({v for r in over for v in r["reason"].split(";")}))))
    return out


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def one(job):
    return members(*job)


if __name__ == "__main__":
    outputs, target = Path(sys.argv[1]), Path(sys.argv[2])
    names = sys.argv[3:] or ["Present", "T1", "T2"]
    jobs = [(n, cases(outputs)[n], s, outputs) for n in names for s in (SHARE, 0.)]
    target.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(min(4, len(jobs))) as pool:
        found = list(pool.map(one, jobs))
    lines = [row for r in found for row in summary(r)]
    write(target / "Summary.csv", lines)
    write(target / "Response.csv", [response(n, case, s) for n in names for case in [cases(outputs)[n]] for s in ("ULS", "SLS") if any(case.glob(f"05_MRSM/RUNS/{s}/*/02_RESULTS/MRSM_Results_V132.json"))])
    for r in found:
        (target / f"{r['name']}_{'AISC' if r['share'] else 'ZERO'}.json").write_text(json.dumps(r), "utf8")
    for row in lines:
        print(row["trial"], row["share_after_buckling"], row["kind"], row["checked"], round(row["largest_use"], 3), row["over"], row["reasons"][:120])
