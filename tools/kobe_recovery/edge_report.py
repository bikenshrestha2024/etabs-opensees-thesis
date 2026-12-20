"""Publish only complete, source-bound edge gravity sets. All forces in kN."""

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

STATES = {
    "Full": "Full gravity",
    "Self": "Self-weight",
    "Edge": "Edge weight only",
    "Slab": "Slab loads only",
    "Seismic": "Seismic preload",
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def checked(folder, layout, count):
    root = folder / layout
    record = json.loads((root / "Verified.json").read_bytes())
    if (
        record["layout"],
        record["supports"],
        record["mapped"],
        record["devices"],
        set(record["states"]),
    ) != (layout, 32, 23, count, set(STATES)):
        raise ValueError(f"{layout} incomplete")
    if (root / "Failure.txt").exists():
        raise ValueError(f"{layout} has a failure receipt")
    model = "OpenSees_Complete_Model_Data_V118.json"
    if record["model_sha256"] != digest(root / "model" / model) or record[
        "parent_sha256"
    ] != digest(folder.parents[1] / "Layouts" / layout / model):
        raise ValueError(f"{layout} model changed")
    for name, sha in record["artifacts"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or digest(path) != sha:
            raise ValueError(f"{layout} changed artifact {name}")
    for case in STATES:
        for name, size in (
            ("Supports", 32),
            ("Base_raw", 55),
            ("Joints", 650),
            ("Transfers", 50),
            ("Storeys", 25),
        ):
            filename = f"{case}_{name}.csv"
            with (root / filename).open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            if filename not in record["artifacts"] or len(rows) != size:
                raise ValueError(filename)
            if name == "Supports":
                err = (
                    sum(float(r["Fz_kN"]) for r in rows)
                    - record["states"][case]["applied_kN"]
                )
                if not abs(err) < 1e-4:
                    raise ValueError(filename)
            if "residual_kN" in rows[0] and not all(
                abs(float(r["residual_kN"])) < 1e-4 for r in rows
            ):
                raise ValueError(filename)
    return record


def summary(a, case):
    r = a["states"][case]
    row = dict(
        layout=a["layout"],
        case=case,
        FVD=a["devices"],
        supports=a["supports"],
        host_weight_kN=a["host_weight_kN"],
        applied_kN=r["applied_kN"],
        reaction_kN=r["reaction_kN"],
        error_Z_kN=r["error_kN_kNm"][2],
        max_force_error_kN=max(map(abs, r["error_kN_kNm"][:3])),
        max_moment_error_kNm=max(map(abs, r["error_kN_kNm"][3:])),
        **{k + "_kN": v for k, v in r["cut_kN"].items()},
        **{
            k: v
            for k, v in r.items()
            if k.startswith(("max_", "peak_", "slab_", "end_", "cut_error"))
        },
    )
    if not all(math.isfinite(v) for v in list(row.values())[2:]):
        raise ValueError("Nonfinite gravity result")
    return row


def publish(folder):
    cases = [
        checked(folder, f"M{i}", n) for i, n in enumerate([0, 0, 20, 0, 20, 0, 40])
    ]
    rows = [summary(a, k) for k in STATES for a in cases]
    with (folder / "Gravity.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    top = max(abs(r["error_Z_kN"]) for r in rows)
    story = max(r["max_storey_kN"] for r in rows)
    joint = max(r["max_edge_joint_kN"] for r in rows)
    html = f"""<!doctype html><html lang="en"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gravity and core edge beams | M0–M6</title>
<style>
body{{background:#eff4f7;color:#152b40;font:16px/1.55 system-ui;margin:0}}main{{margin:auto;max-width:1160px;padding:2% 4%}}
a{{color:#155e79}}nav a{{display:inline-block;margin-right:1.2em}}h1,h2{{line-height:1.2;margin:.5em 0}}
header,section{{background:white;border:1px solid #d4e0e6;border-radius:12px;margin:18px 0;padding:20px}}
header{{border-top:6px solid #14695e}}b{{color:#126458}}.scroll{{overflow:auto}}table{{font-size:14px;width:100%;white-space:nowrap;text-align:right;border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{padding:8px 10px}}th{{background:#203e57;color:white}}tr:nth-child(even){{background:#eaf4f3}}td:first-child,th:first-child{{text-align:left}}
small{{font-size:14px;color:#4a6071}}p{{max-width:95ch}}aside{{border-left:4px solid #ba7624;padding-left:14px}}td a{{margin-left:6px}}
</style><main><nav><a href="../Edge_Review.html">← Modal study</a><a href="Gravity.csv">Download all 35 cases (CSV)</a></nav>
<header><b>EXPORT 5 &nbsp; / &nbsp; OPENSEESPY {cases[0]["opensees"]} &nbsp; / &nbsp; FIRST-ORDER ELASTIC</b>
<h1>Gravity transfer through the core edges</h1>
<p>All 35 static checks balanced. The largest vertical differences were {top:.2e} kN at the foundation, {story:.2e} kN across a storey and {joint:.2e} kN at an edge joint.</p>
<p>Each layout has two continuous 6 m beams per floor at X = 8 and 16 m, from Y = 6 to 12 m. The 600 × 800 mm section follows the main beam with 35% flexural inertia. The 1 m slab grid transitions to 0.5 m along the edges. All 25 floors retain in-plane rigid diaphragms.</p>
<aside>The beams are a proposed change to the exported free edges. This check covers equilibrium. Reinforcement, construction details, nonlinear response and agreement with individual ETABS reactions remain unverified.</aside></header>
<nav>{" ".join(f'<a href="#{k}">{v}</a>' for k, v in STATES.items())}</nav>"""
    notes = {
        "Full": "All dead loads plus 100% live load. The wall columns below refer to the directions of the wall lines. Direct base loads bypass first-storey elements.",
        "Self": "Physical weights of frames and shells only. Both slab and beam follow the project gross-section assumption. Slab overlap and joint solid deductions need construction geometry.",
        "Edge": "Only the 50 new beams carry applied weight. Their 300 m total length adds 3,598.937 kN or 366.864 t per layout. Each loaded beam shares its supporting slab nodes.",
        "Slab": "Slab self-weight, floor finish, partitions and full floor live load. The end sum includes the interior nodal loads plus net force delivered from the slab to the beams. Loads applied directly at the two endpoints bypass the beam interior.",
        "Seismic": "All dead load plus 30% of the source live load, including loads on restrained nodes. This is a static preload check. Effective modal masses are separate.",
    }
    for case, label in STATES.items():
        html += f'<section id="{case}"><h2>{label}</h2><p>{notes[case]}</p><div class="scroll"><table><tr><th>Layout</th><th>FVDs</th><th>Applied ↓</th><th>Reaction ↑</th><th>Columns</th><th>X walls</th><th>Y walls</th><th>Base direct</th><th>Edge end sum</th><th>CSV records</th></tr>'
        for r in rows:
            if r["case"] != case:
                continue
            k = r["layout"]
            cells = "".join(
                f"<td>{r[v]:,.2f}</td>"
                for v in (
                    "applied_kN",
                    "reaction_kN",
                    "columns_kN",
                    "wall_X_kN",
                    "wall_Y_kN",
                    "base_direct_kN",
                    "end_sum_kN",
                )
            )
            files = "".join(
                f'<a href="{k}/{case}_{v}.csv">{v}</a>'
                for v in ("Storeys", "Supports", "Transfers", "Joints")
            )
            html += f"<tr><td>{k}</td><td>{r['FVD']}</td>{cells}<td>{files}</td></tr>"
        html += "</table></div><small>Forces in kN. Edge end sum is an internal transfer and is excluded from the foundation total.</small></section>"
    html += "<section><h2>Model files and checks</h2><p>23 base mesh stations transfer their reactions to 32 physical supports by virtual work. The raw and distributed result sets are alternatives. Use the assembly with the saved base mapping and device definitions. The solver replaces each designated steel diagonal with a Maxwell link and retains the source diagonal weight as a mass allowance. No separate device weight is added.</p>"
    for a in cases:
        k = a["layout"]
        html += f'<p><b>{k}</b> &nbsp; <a href="{k}/model/">Assembly</a> · <a href="{k}/Base_Transfer.json">Base mapping</a> · <a href="{k}/Devices.json">Devices</a> · <a href="{k}/Verified.json">Evidence</a> &nbsp; <small>Retained host allowance {a["host_weight_kN"]:,.2f} kN</small></p>'
    html += '<p>OpenSeesPy references &nbsp; <a href="https://openseespydoc.readthedocs.io/en/latest/src/reactions.html">Reactions</a> · <a href="https://openseespydoc.readthedocs.io/en/latest/src/eleForce.html">Element resisting forces</a> · <a href="https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html">Diaphragms</a></p></section></main></html>'
    (folder / "Gravity.html").write_text(html, encoding="utf-8")
    return rows


if __name__ == "__main__":
    print(len(publish(Path(sys.argv[1]).resolve())), "cases")
