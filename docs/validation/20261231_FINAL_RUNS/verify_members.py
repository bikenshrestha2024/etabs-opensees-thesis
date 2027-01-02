"""Which members of the runs with the final sizes are nonlinear and confined. It reads the files that the solver itself uses and starts nothing.

    python -B docs/validation/20261231_FINAL_RUNS/verify_members.py <outputs folder>

``Bars/<layout>`` is written by the check program of the runs from the live model, in the folder ``Line_Bars`` for the bars of the runs from 1 January 2027 on.
``Prepared`` holds the settings that every run gets. Each count and setting is compared with what the user asked for, and the script stops at the first difference.
[REF docs/validation/20261231_FINAL_RUNS/README.md; docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py]
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "20261230_OUTRIGGER_BEAMS"))
import nonlinear_run

LAYOUTS = [f"M{i}" for i in range(7)]
BRACES = dict(M0=0, M1=20, M2=0, M3=56, M4=36, M5=112, M6=72)
DAMPERS = dict(M0=0, M1=0, M2=20, M3=0, M4=20, M5=0, M6=40)
SETTINGS = dict(all_members_nonlinear=True, nonlinear_walls=True, brace_model="BUCKLING", column_core_model="Concrete04", beam_core_confinement="LITERATURE_CONSISTENT",
                column_core_confinement="LITERATURE_CONSISTENT", coupling_beam_hinge_pinching="TESTED", coupling_beam_hinge_stiffness_factor=20.0,
                inherent_damping_ratio=.025, full_recorders=True, member_histories=True, energy_balance=True, wall_coupling_checks=True, dt_s=.0025, convergence_tolerance=1e-7)


def load(path):
    return json.loads(path.read_bytes())


def prepared_run(root, held, layout):
    """The settings of a run of this layout that takes the bars in ``held``."""
    digest = hashlib.sha256((held / "Setup.json").read_bytes()).hexdigest()
    return next(p.parent for p in sorted(q for place in (root, root / "Proof") for q in place.glob(f"Prepared/OutriggerBeamsT3_{layout}_*/*/Inputs.json")) if load(p.parents[1] / "Identity.json")["setup_sha256"] == digest)


def layout_row(root, layout):
    """Counts of one layout from the ledger of the live model, the design and the prepared run."""
    held = nonlinear_run.bar_folder(root)
    model, design = (load(held / "Bars" / layout / n) for n in ("Designed_Reinforcement_In_Model.json", "Reinforcement_Design.json"))
    checked = load(held / "Linear" / f"T3_{layout}_AISC.json")
    prepared = prepared_run(root, held, layout)
    inputs, config = load(prepared / "Inputs.json"), load(prepared / "Nonlinear_RC_Config.json")
    wrong = {k: config.get(k) for k, v in SETTINGS.items() if config.get(k) != v}
    if wrong:
        raise SystemExit(f"{layout}: other settings {wrong}")
    frames = [r for r in model["layouts"] if r["kind"] in ("BEAM", "COLUMN")]
    if not all(r["core_confined"] and r["core_law"][0] == "Concrete04" and r["fcc_MPa"] > r["fco_MPa"] for r in frames):
        raise SystemExit(f"{layout}: a frame section without a confined core")
    kind = {str(r["section_tag"]): r["kind"] for r in frames}
    elements = [kind[str(tag)] for tag in model["frame_section"].values()]          # every frame element of the model with the kind of its section
    dampers = [d for d in inputs["devices"] if d["kind"] == "FVD"]
    row = dict(layout=layout, beams=elements.count("BEAM"), columns=elements.count("COLUMN"), confined_frame_sections=len(frames),
               wall_shells=model["wall_shells"], shells_with_plate=model["wall_shells_with_steel_plate"],
               piers=len(design["walls"]), piers_with_end_hoops=sum(bool(w["end_bars"] and w["end_hoops"] and w["end_zone_mm"] > 0) for w in design["walls"]),
               coupling_beam_hinges=len(design["coupling_beams"]), braces=len(checked["braces"]), dampers=len(dampers),
               damper_Cd=" ".join(sorted({f"{d['parameters']['Cd']:g}" for d in dampers})), damper_alpha=inputs["plan"]["alpha"] if dampers else "", steel_fy_MPa=model["steel_fy_MPa"])
    want = dict(beams=3300, columns=450, wall_shells=3200, shells_with_plate=3200, piers=225, piers_with_end_hoops=225, coupling_beam_hinges=100, braces=BRACES[layout], dampers=DAMPERS[layout])
    other = {k: row[k] for k, v in want.items() if row[k] != v}
    if other:
        raise SystemExit(f"{layout}: other counts {other}")
    return row, model["layouts"]


def strengths(found):
    """Unconfined and confined strength of every kind of section, from the material laws in the model."""
    rows, kinds = [], {}
    for r in (r for r in found if "fcc_MPa" in r):                   # the wall panels between the ends have the plain law
        name = f"Beams {r['width_mm']:.0f} × {r['depth_mm']:.0f}" if r["kind"] == "BEAM" else f"Columns {r['width_mm']:.0f} × {r['depth_mm']:.0f}" if r["kind"] == "COLUMN" else "Wall ends 600"
        kinds.setdefault(name, []).append(r)
    for name, group in sorted(kinds.items()):
        rows.append(dict(element=name, sections=len(group), cube_MPa=45, unconfined_cylinder_MPa=36, confined_low_MPa=round(min(r["fcc_MPa"] for r in group), 1),
                         confined_high_MPa=round(max(r["fcc_MPa"] for r in group), 1), limit_strain_low=round(min(r["eps_cu"] for r in group), 4), limit_strain_high=round(max(r["eps_cu"] for r in group), 4)))
    return rows


def save(name, rows):
    with (HERE / name).open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(outputs):
    root = Path(outputs, "OutriggerBeams/T3/Nonlinear_M0_M6")
    found = [layout_row(root, m) for m in LAYOUTS]
    first = strengths(found[0][1])
    if any(strengths(laws) != first for _, laws in found):
        raise SystemExit("The layouts do not have the same sections")
    save("Members.csv", [r for r, _ in found])
    save("Strengths.csv", first)
    save("Settings.csv", [dict(setting=k, value=v) for k, v in SETTINGS.items()])
    for r in (*(r for r, _ in found), *first):
        print(*r.values(), sep=" | ")


if __name__ == "__main__":
    main(sys.argv[1])
