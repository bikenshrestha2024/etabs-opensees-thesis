"""Give one trial building its bars for the nonlinear run. No solver runs here.

The beams above the braces get the bars of the member design. A wall pier gets more bars only where the check of the present bars asks for them.
Every other beam, column, wall and coupling beam keeps the bars of the present building. The adapter, the recorder of the wall cuts and the hashes are copied into the trial folder, so later changes elsewhere cannot reach the run.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py <outputs folder> <member design, for example T1_AISC.json>
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py <outputs folder> --all <folder with M0 to M6 and Tables>
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py <outputs folder> --final <folder with M0 to M6 and Tables>
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py <outputs folder> --second <folder with M0 to M6 and Tables>
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py <outputs folder> --pairs <folder with M0 to M6 and Tables>

The second form prepares all seven layouts with one set of bars in the folder Nonlinear_M0_M6. Every member must pass in every layout first.
The third form does the same for the final sizes (Trial 3) and gives the folder its own copy of the solver code of this repository.
The fourth form puts a second set of bars for the same building into the folder ``Line_Bars`` of the queue. New runs take it, and older runs keep the first set.
The fifth form does the same with a third set in ``Pair_Bars``. Only earthquakes without any run take it, so M0 to M6 of one earthquake keep the same bars.
Its Setup.json is written last, after check_adapter.py compared the bars of all seven models with the tables.
[REF NBC105-2025 Annex A 4.1.2-4.1.3, printed pp. 60-64; IS 456:2000 26.3.2; docs/validation/20261229_REVIEW42/Adapter/README.md; README.md beside this file]
"""
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STUDY, BASE, STOREYS_55 = "OutriggerBeamsT1", "OutriggerBeams/T1", 5
COVER, HOOP_ALLOWANCE = 25., 16.                 # as in components.nbc105.reinforcement_design
PINNED = "OpenSees_Complete_Model_Data_V118.json", "OpenSees_Complete_Model_Config_V118.json"
ALL = "Nonlinear_M0_M6"
CHECK_GIB = 2.                                   # free memory for each model that is built at the same time
CHECKED = "beams_present_bars", "columns_present_bars", "walls_present_bars", "coupling_beams_present_bars", "braces"
FINAL = "OutriggerBeamsT3", "OutriggerBeams/T3"  # the final sizes, docs/validation/20261230_FINAL_SIZES


def use_final():
    """From here on the scripts of this folder work on the final sizes (Trial 3) instead of Trial 1."""
    global STUDY, BASE
    import nonlinear_run

    STUDY, BASE = nonlinear_run.STUDY, nonlinear_run.BASE = FINAL


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def swap(text, changes):
    """Replace each old text exactly once. A source that changed is refused."""
    for old, new in changes:
        if text.count(old) != 1:
            raise ValueError(f"The source changed: {old}")
        text = text.replace(old, new)
    return text


def fibres(row):
    """The section of one beam zone as the adapter reads it: (kind, width, depth, fck, bars, cover, hoop, pitch, tied bar, legs across, legs down).

    A bar is (across, up, area) from the middle of the section, in mm. Layers stand where the member design put them.
    """
    width, depth, edge, bars = row["width_mm"], row["depth_mm"], COVER + HOOP_ALLOWANCE, []
    for face, up in (("top", 1), ("bottom", -1)):
        count, size, layers = row[face]
        if count % layers or count // layers < 2:
            raise ValueError(f"{row['beam']} {row['zone']}: {count} bars do not fill {layers} equal layers.")
        each, half, step = count // layers, width / 2 - edge - size / 2, size + max(size, 25.)
        if 2 * half / (each - 1) - size < max(size, 25.) - 1e-6:
            raise ValueError(f"{row['beam']} {row['zone']}: the bars stand too close.")
        bars += [(-half + 2 * half * i / (each - 1), up * (depth / 2 - edge - size / 2 - k * step), math.pi * size ** 2 / 4)
                 for k in range(layers) for i in range(each)]
    count, size = row["side"]
    bars += [(side * (width / 2 - edge - size / 2), depth * (i / (count + 1) - .5), math.pi * size ** 2 / 4) for i in range(1, count + 1) for side in (-1, 1)]
    hoops = row["hoops"]
    if row.get("reason") or hoops["hoop_mm"] > HOOP_ALLOWANCE:
        raise ValueError(f"{row['beam']} {row['zone']} is not a finished design.")
    return ("BEAM", width, depth, row["fck_MPa"], bars, COVER, hoops["hoop_mm"], hoops["spacing_mm"], min(row["top"][1], row["bottom"][1]), hoops["legs"], 2 + count)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def tables(present, design, target, frames):
    """Copy the bar tables of the present building and put the new beams in. Returns the number of changed zones."""
    new = {(b["beam"], b["zone"]): b for b in design["beams"] if b["beam"] in design["clear_spans_m"]}
    if len(design["clear_spans_m"]) != 56:
        raise ValueError("Not the 56 beams above the braces.")
    return write_tables(present, new, design["wall_bar_changes"], target, frames)


def write_tables(present, new, wall_changes, target, frames):
    """Copy the bar tables ``present`` with other beam zones and more wall bars. No place of a member changes."""
    held, places, changed = {r["id"]: r for r in rows(present / "Sections.csv")}, rows(present / "Map.csv"), 0
    for place in places:
        beam = new.get((place["member"], place["zone"])) if place["kind"] == "BEAM" else None
        if beam:
            if json.loads(place["indices"]) != beam["segments"]:
                raise ValueError(f"{place['member']} {place['zone']}: other segments.")
            section = fibres(beam)
            code = frames.ident(frames.signature(section))[:16]
            held.setdefault(code, {k: str(v) for k, v in frames.row_record(code, section).items()})
            place.update(source="TRIAL1", matched_id=code, width_change="1", bar_change="1", hoop_change="1")
            changed += 1
    if changed != len(new):
        raise ValueError(f"{changed} of {len(new)} new zones found their place.")
    used = {p["matched_id"] for p in places}
    target.mkdir(parents=True)
    for name, table in (("Sections.csv", [r for k, r in held.items() if k in used]), ("Map.csv", places)):
        with (target / name).open("x", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(table[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(table)
    walls, more = json.loads((present / "WallAndHeader.json").read_bytes()), dict(wall_changes)
    for wall in walls["walls"]:
        values = more.pop(wall["pier"], {})
        if set(values) - {"web_bars", "web_ratio", "horizontal_bars", "horizontal_ratio"} or any(values[k] < wall[k] for k in values if k.endswith("ratio")):
            raise ValueError(f"{wall['pier']}: only more web or horizontal bars are allowed.")
        wall.update(values)
    if more:
        raise ValueError(f"Unknown piers: {sorted(more)[:3]}")
    (target / "WallAndHeader.json").write_text(json.dumps(walls, sort_keys=True, separators=(",", ":")) + "\n", "utf8", newline="")
    (target / "Digest.json").write_text(json.dumps({n: sha(target / n) for n in ("Map.csv", "Sections.csv", "WallAndHeader.json")}, sort_keys=True) + "\n", "utf8", newline="")
    return changed


def adapter_text(text, table_hash, frame_hash, pins_hash):
    """The published adapter, bound to the trial instead of the present building. Its checks stay."""
    start = text.index("STUDIES = {")
    studies = text[start:text.index("\n", start)]
    old = lambda key: next(line for line in text.splitlines() if line.startswith(key + " = "))
    return swap(text, [(studies, f'STUDIES = {{"{STUDY}": ("{BASE}", {STOREYS_55})}}'), (old("TABLE_HASH"), f'TABLE_HASH = "{table_hash}"'),
                       (old("FRAME_HASH"), f'FRAME_HASH = "{frame_hash}"'), (old("PINS_HASH"), f'PINS_HASH = "{pins_hash}"'),
                       ('tables = frames / "Tables"', 'tables = HERE / "Tables"'),
                       ('build = read(root / "Build" / f"Built{layout}.json")', 'build = read(root / ("Built.json" if layout == "M5" else f"Built_{layout}.json"))')])


def recorder_text(text):
    """The published recorder of the wall cuts, which also accepts this trial."""
    return swap(text, [('family in ("TrialF", "U55R39", "C36R40", "L5R40")', f'family in ("TrialF", "U55R39", "C36R40", "L5R40", "{STUDY}")'),
                       ('"L5R40": [55] * 5 + [36] * 20,', f'"L5R40": [55] * 5 + [36] * 20,\n                "{STUDY}": [55] * {STOREYS_55} + [36] * {25 - STOREYS_55},')])


def engine_pins(present, engine):
    """Hashes of the engine files. Only the size check may differ from the engine of the present building."""
    found = {name: sha(engine / "components" / name) for name in present}
    other = [name for name in present if found[name] != present[name]]
    if other != ["model/common_sections.py"]:
        raise ValueError(f"Other engine files changed: {other}")
    return found


def all_pins(engine):
    """Hashes of every program file of the solver code."""
    top = engine / "components"
    return {p.relative_to(top).as_posix(): sha(p) for p in sorted(top.rglob("*.py")) if "__pycache__" not in p.parts}


def copy_program(program, old, new):
    """The solver code of the repository with the same files beside it as in the ``old`` copy. Files that only the old copy has are kept."""
    skip = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(program / "components", new / "components", ignore=skip)
    for path in sorted(old.rglob("*")):
        name = path.relative_to(old)
        if path.is_file() and name.parts[0] != "components" and "__pycache__" not in name.parts:
            (new / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(program / name if (program / name).is_file() else path, new / name)


def own_engine(text):
    """The adapter takes the solver code beside it."""
    return swap(text, [('engine = root / "Engine"', 'engine = HERE.parent / "Engine"')])


def own_cages(text):
    """The final walls have their own end cages at every pier, so the model adds none."""
    return swap(text, [('assert ledger["pier_ends_confined_beyond_the_design"]==132',
                        'assert len(arm.schedule["walls"])==225 and all(w["end_bars"] and w["end_hoops"] and w["end_zone_mm"] > 0 for w in arm.schedule["walls"])\n'
                        '    assert ledger["pier_ends_confined_beyond_the_design"]==0')])


def runner_text(text):
    """The run script, bound to the building in use."""
    return swap(text, [('STUDY, BASE = "OutriggerBeamsT1", "OutriggerBeams/T1"', f'STUDY, BASE = "{STUDY}", "{BASE}"')]) if STUDY != "OutriggerBeamsT1" else text


def all_pass(designs):
    """Stop unless every member of every layout passes with the bars it gets."""
    for layout, design in designs.items():
        for kind in CHECKED:
            over = [r for r in design[kind] if r["reason"] or float(r["use"]) > 1]
            if over:
                raise ValueError(f"{layout}: {len(over)} of {kind} do not pass.")


def common_files(root, here, text, table_hash, frame_hash):
    """Adapter, recorder of the wall cuts, intervals and run script beside each other, all bound to this trial."""
    source = ROOT / "docs/validation/20261229_REVIEW42/Adapter"
    (here / "matched_sections.py").write_text(adapter_text((source / "matched_sections.py").read_text("utf8"), table_hash, frame_hash, hashlib.sha256(text.encode()).hexdigest()), "utf8", newline="")
    shutil.copyfile(source / "check_adapter.py", here / "check_adapter.py")
    cuts, tools = root / "wall_cuts", ROOT / "tools/preview50_wall"
    cuts.mkdir()
    (cuts / "__init__.py").write_text("", "utf8")
    for name in ("coverage.py", "gorkha.py"):
        shutil.copyfile(tools / name, cuts / name)
    (cuts / "step_cuts.py").write_text(recorder_text((tools / "step_cuts.py").read_text("utf8")), "utf8", newline="")
    (root / "Intervals").mkdir()
    shutil.copyfile(ROOT / "REPORTS/STUDIES/Peak_Times_8_Earthquakes/Intervals.json", root / "Intervals/Intervals.json")
    (root / "nonlinear_run.py").write_text(runner_text((HERE / "nonlinear_run.py").read_text("utf8")), "utf8", newline="")


def setup_all(outputs, results):
    """One set of bars for M0 to M6. The tables were checked in every layout, so the results must name the same models."""
    trial, final = outputs / BASE, STUDY == FINAL[0]
    label = STUDY[-2:]                         # T1 or T3
    root, layouts = trial / ALL, [f"M{i}" for i in range(7)]
    here = root / "Adapter"
    if here.exists():
        raise ValueError("The adapter exists already.")
    designs = {m: json.loads((results / m / f"{label}_{m}_AISC.json").read_bytes()) for m in layouts}
    all_pass(designs)
    cases = {}
    for m in layouts:
        case, built = trial / "Cases" / m, json.loads((trial / ("Built.json" if m == "M5" else f"Built_{m}.json")).read_bytes())
        model, config = (sha(case / name) for name in PINNED)
        if not model == built["model_sha256"] == designs[m]["model_sha256"] or config != built["config_sha256"]:
            raise ValueError(f"{m}: the check belongs to another model.")
        header = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / f"ULS_TBI_{model[:12]}_{config[:12]}.json"
        cases[m] = dict(model=model, config=config, header=sha(header))
    for name, digest in json.loads((results / "Tables/Digest.json").read_bytes()).items():
        if sha(results / "Tables" / name) != digest:
            raise ValueError(f"The bar table {name} changed after the check.")
    shutil.copytree(results / "Tables", here / "Tables")
    frames, hashes = load("frame40", outputs / "Study40/Frames/frame40.py"), set()
    for m in layouts:
        sections = frames.read_sections(here / "Tables", json.loads((trial / "Cases" / m / PINNED[0]).read_bytes()))
        hashes.add(frames.digest({k: frames.signature(v) for k, v in sections.items()}))
    frame_hash, = hashes                                                                        # the same section on the same member in every layout
    if final:
        copy_program(ROOT, trial / "Engine", root / "Engine")
        pins = all_pins(root / "Engine")
    else:
        pins = engine_pins(json.loads((outputs / "Study42/Adapter/Pins.json").read_bytes())["L5R40"]["engine"], trial / "Engine")
    text = json.dumps({STUDY: dict(cases=cases, engine=pins)}, indent=1, sort_keys=True) + "\n"
    (here / "Pins.json").write_text(text, "utf8", newline="")
    common_files(root, here, text, sha(here / "Tables/Digest.json"), frame_hash)
    if final:
        for name, change in (("matched_sections.py", own_engine), ("check_adapter.py", own_cages)):
            (here / name).write_text(change((here / name).read_text("utf8")), "utf8", newline="")
        (root / "Linear").mkdir()
        for m in layouts:
            shutil.copyfile(results / m / f"{label}_{m}_AISC.json", root / "Linear" / f"{label}_{m}_AISC.json")
    (root / "Bars").mkdir()                    # check_adapter.py writes one folder per layout here
    result = dict(study=STUDY, frame_sha256=frame_hash, table_sha256=sha(here / "Tables/Digest.json"), cases={m: dict(model_sha256=c["model"], config_sha256=c["config"]) for m, c in cases.items()},
                  design_sha256={m: sha(results / m / f"{label}_{m}_AISC.json") for m in layouts})
    (root / "Setup.json").write_text(json.dumps(result, indent=2) + "\n", "utf8", newline="")
    return result


def copy_recorders(root):
    """The recorder module of the program beside the runs. The locked solver code of the folder stays as it is, see nonlinear_run.own_recorders."""
    source, target = ROOT / "components/nonlinear_time_history/full_recorders.py", Path(root) / "Recorders/full_recorders.py"
    if target.exists() and sha(target) != sha(source):
        raise ValueError("The runs have another recorder module already.")
    target.parent.mkdir(exist_ok=True)
    shutil.copyfile(source, target)
    return sha(target)


def second_adapter(text, table_hash, frame_hash):
    """The adapter of the first set of bars with the new tables. It lies one folder deeper, and everything else stays."""
    old = lambda key: next(line for line in text.splitlines() if line.startswith(key + " = "))
    return swap(text, [(old("TABLE_HASH"), f'TABLE_HASH = "{table_hash}"'), (old("FRAME_HASH"), f'FRAME_HASH = "{frame_hash}"'),
                       ('engine = HERE.parent / "Engine"', 'engine = HERE.parents[1] / "Engine"')])


def checked_bars(outputs, here, layout):
    """Put the bars into the model of one layout and compare every fibre and hinge with the tables. No solver runs."""
    settings = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    settings.pop("PYTHONPATH", None)
    return subprocess.Popen([sys.executable, "-B", str(here / "Adapter/check_adapter.py"), STUDY, layout, str(here / "Bars" / layout), "--outputs", str(outputs)], env=settings,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf8", creationflags=0x08000000 if os.name == "nt" else 0)


def new_events(root):
    """The earthquakes of the queue without a started run, in the order of the queue."""
    runs = json.loads((root / "Queue.json").read_bytes())["runs"]
    begun = {r["event"] for r in runs if r["state"] not in ("WAITING", "REMOVED")}
    return [e for e in dict.fromkeys(r["event"] for r in runs) if e not in begun]


def setup_pairs(outputs, results):
    """The third set of bars, for the earthquakes that have no run yet."""
    import nonlinear_run

    return setup_second(outputs, results, nonlinear_run.PAIR_BARS, dict(events=new_events(outputs / BASE / ALL)))


def setup_second(outputs, results, place=None, more=None):
    """New bars for the building of the queue. Every member must pass with them in every layout, and the models, the solver and the settings stay."""
    import nonlinear_run

    trial, label, layouts = outputs / BASE, STUDY[-2:], [f"M{i}" for i in range(7)]
    root = trial / ALL
    here = root / (place or nonlinear_run.SECOND_BARS)
    if not (root / "Setup.json").is_file():
        raise ValueError("The first set of bars is missing.")
    if here.exists():
        raise ValueError(f"The set of bars in {here.name} exists already.")
    first = json.loads((root / "Setup.json").read_bytes())
    designs = {m: json.loads((results / m / f"{label}_{m}_AISC.json").read_bytes()) for m in layouts}
    all_pass(designs)
    for m in layouts:
        if designs[m]["model_sha256"] != first["cases"][m]["model_sha256"]:
            raise ValueError(f"{m}: the check belongs to another model.")
    for name, digest in json.loads((results / "Tables/Digest.json").read_bytes()).items():
        if sha(results / "Tables" / name) != digest:
            raise ValueError(f"The bar table {name} changed after the check.")
    shutil.copytree(results / "Tables", here / "Adapter/Tables")
    frames, hashes = load("frame40", outputs / "Study40/Frames/frame40.py"), set()
    for m in layouts:
        sections = frames.read_sections(here / "Adapter/Tables", json.loads((trial / "Cases" / m / PINNED[0]).read_bytes()))
        hashes.add(frames.digest({k: frames.signature(v) for k, v in sections.items()}))
    frame_hash, = hashes                                                                        # the same section on the same member in every layout
    table_hash = sha(here / "Adapter/Tables/Digest.json")
    for name in ("Pins.json", "check_adapter.py"):
        shutil.copyfile(root / "Adapter" / name, here / "Adapter" / name)
    (here / "Adapter/matched_sections.py").write_text(second_adapter((root / "Adapter/matched_sections.py").read_text("utf8"), table_hash, frame_hash), "utf8", newline="")
    (here / "Linear").mkdir()
    (here / "Bars").mkdir()
    for m in layouts:
        shutil.copyfile(results / m / f"{label}_{m}_AISC.json", here / "Linear" / f"{label}_{m}_AISC.json")
    at_once = max(1, min(len(layouts), int(nonlinear_run.free()["ram"] // CHECK_GIB)))              # other runs may be at work
    for m, check in (pair for k in range(0, len(layouts), at_once) for pair in [(m, checked_bars(outputs, here, m)) for m in layouts[k:k + at_once]]):
        said, _ = check.communicate()
        print(said.strip()[-300:], flush=True)
        if check.returncode or not (here / "Bars" / m / "Verified.json").is_file():
            raise ValueError(f"{m}: the bars of the model differ from the table.")
    result = dict(first, frame_sha256=frame_hash, table_sha256=table_hash, design_sha256={m: sha(here / "Linear" / f"{label}_{m}_AISC.json") for m in layouts}, **(more or {}))
    (here / "Setup.json").write_text(json.dumps(result, indent=2) + "\n", "utf8", newline="")
    return result


def setup(outputs, design_file):
    root = outputs / BASE
    here, design, built = root / "Nonlinear/Adapter", json.loads(design_file.read_bytes()), json.loads((root / "Built.json").read_bytes())
    case = root / "Cases/M5"
    model, config = (sha(case / name) for name in PINNED)
    if any(r["reason"] for kind in ("beams_present_bars", "columns_present_bars", "walls_raised_bars", "coupling_beams_present_bars", "braces") for r in design[kind]):
        raise ValueError("A member does not pass with the bars it would get.")
    if not model == built["model_sha256"] == design["model_sha256"] or config != built["config_sha256"]:
        raise ValueError("The bars belong to another model.")
    header = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / f"ULS_TBI_{model[:12]}_{config[:12]}.json"
    if here.exists():
        raise ValueError("The adapter exists already.")
    frames = load("frame40", outputs / "Study40/Frames/frame40.py")
    changed = tables(outputs / "Study40/Frames/Tables", design, here / "Tables", frames)
    payload = json.loads((case / PINNED[0]).read_bytes())
    sections = frames.read_sections(here / "Tables", payload)
    frame_hash = frames.digest({k: frames.signature(v) for k, v in sections.items()})
    present = json.loads((outputs / "Study42/Adapter/Pins.json").read_bytes())["L5R40"]
    pins = {STUDY: dict(cases=dict(M5=dict(model=model, config=config, header=sha(header))), engine=engine_pins(present["engine"], root / "Engine"))}
    text = json.dumps(pins, indent=1, sort_keys=True) + "\n"
    (here / "Pins.json").write_text(text, "utf8", newline="")
    common_files(root / "Nonlinear", here, text, sha(here / "Tables/Digest.json"), frame_hash)
    result = dict(study=STUDY, changed_zones=changed, changed_piers=len(design["wall_bar_changes"]), sections=len({frames.ident(frames.signature(v)) for v in sections.values()}), frame_sha256=frame_hash,
                  table_sha256=sha(here / "Tables/Digest.json"), model_sha256=model, config_sha256=config, design_sha256=sha(design_file))
    (root / "Nonlinear/Setup.json").write_text(json.dumps(result, indent=2) + "\n", "utf8", newline="")
    return result


if __name__ == "__main__":
    whole = {"--all": setup_all, "--final": setup_all, "--second": setup_second, "--pairs": setup_pairs}.get(sys.argv[2], setup)
    if sys.argv[2] in ("--final", "--second", "--pairs"):
        use_final()
    print(json.dumps(whole(Path(sys.argv[1]).resolve(), Path(sys.argv[-1]).resolve())))
