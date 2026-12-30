"""Bind the seven selected short ULS windows to Claude's checked T3 models.

Run from the source workspace with the local outputs directory. Staging never
starts a history. Repeated calls check the same receipts and preserve existing runs.
[REF docs/source/docs/validation/20261230_REVIEW57/batch57.py.md]
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TRIALS = HERE.parent / "20261230_OUTRIGGER_BEAMS"
sys.path[:0] = [str(TRIALS), str(ROOT)]
import nonlinear_run as nr
import nonlinear_setup as ns

STUDY, BASE, PLACE = "OutriggerBeamsT3", "OutriggerBeams/T3", "Critical"
FILES = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
FINAL = FILES / "FINAL_SIZES"
PINS = {
    "Layouts.csv": "8cab90af9b706d61fb2d21fc6a2ed527d21fb42fa5ee63a80c9df4306e7982a4",
    "Final_Sizes_M0-M6.xlsx": "faee210b4ab23c74e550f8f8fdecc4654f930665bae22aa40d984fde1f67a5a2",
    "Final_Sizes_M0-M6.docx": "75c2bd692c143a935b761f3b9dd7787a6b03d7eb1c69d248f2f9d87887e289ac",
}
TABLE = "d1522343e09922212f6d796d1f1cbfd41fdd849ced89964a391953a766b41d19"
ORDER = ["M2", "M4", "M6", "M5", "M0", "M1", "M3"]
PICKS = [
    "Kocaeli",
    "Loma Prieta",
    "Gorkha",
    "Gorkha",
    "Loma Prieta",
    "Gorkha",
    "Gorkha",
]
read, sha = nr.read, nr.sha


def audited_inputs(outputs):
    """Check released dimensions, all original member gates and actual material cards."""
    from components.nonlinear_time_history import designed_reinforcement as dr

    trial = outputs / BASE
    tables = trial / "Tables"
    for name, digest in PINS.items():
        assert sha(FINAL / name) == digest, name
    assert sha(tables / "Digest.json") == TABLE
    for name, digest in read(tables / "Digest.json").items():
        assert sha(tables / name) == digest
        assert (tables / name).read_bytes().replace(b"\r\n", b"\n") == (
            HERE.parent / "20261230_FINAL_SIZES/Tables" / name
        ).read_bytes().replace(b"\r\n", b"\n")
    cores = []
    for row in ns.rows(tables / "Sections.csv"):
        assert float(row["fck_MPa"]) == 45 and float(row["fy_MPa"]) == 550
        core = dr.confined_concrete(
            *[
                float(row[k])
                for k in [
                    "width_mm",
                    "depth_mm",
                    "cover_mm",
                    "link_mm",
                    "pitch_mm",
                    "tie_bar_mm",
                ]
            ],
            int(row["legs_y"]),
            int(row["legs_z"]),
            36,
            0.002,
            550,
            0.6,
        )
        dr.checked_concrete04(core, 36, 0.002, row["kind"])
        cores.append(
            dict(section=row["id"], kind=row["kind"], grade=45, fco_MPa=36, **core)
        )
    assert len(cores) == len({c["section"] for c in cores}) == 172
    layouts = ns.rows(FINAL / "Layouts.csv")
    assert len(layouts) == 7 and {x["layout"] for x in layouts} == set(ORDER)
    frames = ns.load("frame40", outputs / "Study40/Frames/frame40.py")
    cases, hashes = {}, set()
    for x in layouts:
        m = x["layout"]
        assert x["over"] == "0" and x["verdict"] == "Pass"
        assert all(
            0 < float(x[k]) <= 1
            for k in ("beams", "columns", "joints", "walls", "coupling", "braces")
            if x[k]
        )
        case = trial / "Cases" / m
        built = read(trial / ("Built.json" if m == "M5" else f"Built_{m}.json"))
        assert (
            built["layout"],
            built["study"],
            built["dampers"],
            built["steel_legs"],
        ) == (m, STUDY, int(x["dampers"]), int(x["steel_legs"]))
        assert built["sizes_mm"] == {
            "650 x 950": 330,
            "650 x 1050": 342,
            "950 x 1150": 78,
        }
        model, config = (sha(case / n) for n in ns.PINNED)
        assert (model, config) == (built["model_sha256"], built["config_sha256"])
        sections = frames.read_sections(tables, read(case / ns.PINNED[0]))
        hashes.add(frames.digest({k: frames.signature(v) for k, v in sections.items()}))
        cases[m] = {"model_sha256": model, "config_sha256": config}
    (frame,) = hashes
    return cases, frame, cores


def put(path, raw):
    if path.exists():
        assert path.read_bytes() == raw, path
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)


def save(path, obj):
    put(
        path,
        (json.dumps(obj, indent=1, sort_keys=True, allow_nan=False) + "\n").encode(),
    )


def selected(outputs, source):
    picks = [i for i in ns.rows(source) if i["selected"] == "1"]
    assert len(picks) == 7 and {x["layout"] for x in picks} == set(ORDER)
    jobs = read(outputs / "Study42/Trials/Matrix.json")
    rows = []
    for m, event in zip(ORDER, PICKS, strict=True):
        (i,) = (x for x in picks if x["layout"] == m)
        assert (i["event"], i["axis"], i["part"], i["rank"]) == (event, "XY", "1", "1")
        (job,) = (
            j
            for j in jobs
            if j["id"] == "L5R40_" + m + "_" + event.replace(" ", "-") + "_XY_ULS_1"
        )
        plan = job["plan"]
        assert (plan["start_s"], plan["duration_s"]) == (
            float(i["start_s"]),
            float(i["duration_s"]),
        )
        nr.motions(outputs, job)
        rows.append(
            {
                "layout": m,
                "event": event,
                "orientation": "XY",
                "part": 1,
                "start_s": plan["start_s"],
                "length_s": plan["duration_s"],
            }
        )
    return rows


def stage(outputs, source):
    trial = outputs / BASE
    root = trial / PLACE
    cases, frame, cores = audited_inputs(outputs)
    jobs = selected(outputs, source)
    linear = outputs / "Study57/Linear"
    design = {}
    ns.STUDY, ns.BASE = STUDY, BASE
    for m in ORDER:
        f = linear / f"T3_{m}_AISC.json"
        data = read(f)
        assert (
            data["model_sha256"] == cases[m]["model_sha256"]
            and data["name"] == f"T3_{m}"
            and data["share"] == 0.3
        )
        from check_trials import joint_result

        ns.all_pass({m: data})
        assert len(data["joints_present_bars"]) == 900
        assert all(
            not row["reason"] and float(row["use"]) <= 1
            for row in map(joint_result, data["joints_present_bars"])
        )
        design[m] = sha(f)
        put(root / "Linear" / f.name, f.read_bytes())
    save(
        root / "Setup.json",
        {
            "study": STUDY,
            "cases": cases,
            "frame_sha256": frame,
            "table_sha256": TABLE,
            "design_sha256": design,
            "critical_sha256": sha(source),
            "schedule": PINS,
            "plan": jobs,
            "scope": "Seven isolated ULS peak windows. Numerical research only.",
        },
    )
    save(root / "FrameCores.json", cores)
    save(root / "Paths.json", {"repository": str(ROOT)})
    here = root / "Adapter"
    if not (root / "nonlinear_run.py").exists():
        here.mkdir(parents=True, exist_ok=True)
        ns.common_files(root, here, "", TABLE, frame)
        runner = root / "nonlinear_run.py"
        raw = ns.swap(
            runner.read_text("utf8"),
            [
                (
                    'STUDY, BASE = "OutriggerBeamsT1", "OutriggerBeams/T1"',
                    f'STUDY, BASE = "{STUDY}", "{BASE}"',
                ),
                ('choices=("Nonlinear", "Nonlinear_M0_M6")', 'choices=("Critical",)'),
                ('default="Nonlinear", choices=', 'default="Critical", choices='),
                (
                    'str(root / "Adapter"), str(root)',
                    'str(root / "Adapter" / a.layout), str(root)',
                ),
                (
                    '    target = root / ("Runs" if a.run else "Prepared")',
                    '    assert any((r["layout"], r["event"], r["orientation"], r["part"]) == (a.layout,a.event,a.orientation,a.part) for r in read(root / "Setup.json")["plan"])\n    target = root / ("Runs" if a.run else "Prepared")',
                ),
            ],
        )
        runner.write_text(raw, encoding="utf8", newline="\n")
    for name in ("Logs", "Bars", "Runs", "Prepared"):
        (root / name).mkdir(exist_ok=True)
    put(root / "nonlinear_queue.py", (HERE / "dispatch57.py").read_bytes())
    print(
        STUDY,
        len(jobs),
        frame,
        "cores",
        len(cores),
        min(x["ecu"] - x["ecc"] for x in cores),
        flush=True,
    )


def bind(outputs, m):
    """Freeze each layout independently once its own 96-mode result exists."""
    trial = outputs / BASE
    root = trial / PLACE
    here = root / "Adapter" / m
    setup = read(root / "Setup.json")
    data = setup["cases"][m]
    model, config = (data[k + "_sha256"] for k in ("model", "config"))
    header = (
        trial
        / "Cases"
        / m
        / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand"
        / f"ULS_TBI_{model[:12]}_{config[:12]}.json"
    )
    result = read(header)
    assert (
        len(result["lintels"]) == 100
        and result["modal_static_solves"] == result["nmodes"] == 96
        and min(result["effective_modal_mass_ratio"].values()) >= 0.9
    )
    ns.STUDY, ns.BASE = STUDY, BASE
    engine = ns.engine_pins(
        read(outputs / "Study42/Adapter/Pins.json")["L5R40"]["engine"], trial / "Engine"
    )
    save(
        here / "Pins.json",
        {
            STUDY: {
                "cases": {m: {"model": model, "config": config, "header": sha(header)}},
                "engine": engine,
            }
        },
    )
    source = ROOT / "docs/validation/20261229_REVIEW42/Adapter"
    adapter = ns.adapter_text(
        (source / "matched_sections.py").read_text("utf8"),
        TABLE,
        setup["frame_sha256"],
        sha(here / "Pins.json"),
    )
    put(here / "matched_sections.py", adapter.encode())
    # T3 carries its end cages on every pier. T1 required 132 additional cages.
    checker = ns.swap(
        (source / "check_adapter.py").read_text("utf8"),
        [
            (
                'assert ledger["pier_ends_confined_beyond_the_design"]==132',
                'assert len(arm.schedule["walls"]) == 225 and all(w["end_bars"] and w["end_hoops"] and w["end_zone_mm"] > 0 for w in arm.schedule["walls"])\n    assert ledger["pier_ends_confined_beyond_the_design"]==0',
            )
        ],
    )
    put(here / "check_adapter.py", checker.encode())
    tabs = trial / "Tables"
    for name in ["Digest.json", *read(tabs / "Digest.json")]:
        put(here / "Tables" / name, (tabs / name).read_bytes())
    bars = root / "Bars" / m
    if not (bars / "Verified.json").exists():
        env = dict(os.environ, OPENSEES_LINTEL_FY_MPA="550", PYTHONUTF8="1")
        env.pop("PYTHONPATH", None)
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(here / "check_adapter.py"),
                STUDY,
                m,
                str(bars),
                "--outputs",
                str(outputs),
            ],
            env=env,
            check=True,
            cwd=trial / "Engine",
            timeout=600,
        )
    v = read(bars / "Verified.json")
    assert (
        v["verified_commands"]
        and not v["solver_run"]
        and v["layout"] == m
        and v["study"] == STUDY
    )
    assert (
        v["model_sha256"],
        v["config_sha256"],
        v["header_sha256"],
        v["mechanical_frame_sha256"],
    ) == (model, config, sha(header), setup["frame_sha256"])
    assert (v["beams"], v["columns"], v["pier_shells"], v["piers"], v["headers"]) == (
        3300,
        450,
        3200,
        225,
        100,
    )
    assert all(sha(bars / n) == h for n, h in v["sha256"].items())
    assert v["max_elastic_CQC_over_design_strength"] <= 1
    print(
        m,
        "verified",
        v["sections"],
        v["max_elastic_CQC_over_design_strength"],
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must remain enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("outputs", type=Path)
    p.add_argument("--stage", type=Path)
    p.add_argument("--bind", choices=ORDER)
    args = p.parse_args()
    out = args.outputs.resolve()
    if args.stage:
        stage(out, args.stage)
    if args.bind:
        bind(out, args.bind)
    if not (args.stage or args.bind):
        print(audited_inputs(out)[1])
