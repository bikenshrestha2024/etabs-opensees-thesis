"""One page with the 3D building of M0 to M6, the size and use of every member, and how far each check and earthquake run is.

The page only reads saved results. It starts no analysis and changes no model. ``serve`` shows it live on this computer, ``save`` writes one file.
[REF docs/source/components/ui/progress_board.py.md]
"""

from __future__ import annotations

import argparse
import csv
import functools
import json
import math
import re
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from components.inputs.output_contract import atomic_json
from components.model.outrigger_layout import MODEL
from components.model.run_all_checks import STATUS, latest_run
from components.nbc105 import brace_end
from components.nonlinear_time_history import run_health
from components.nonlinear_time_history.buckling_braces import deformation_limits
from components.shared.file_hashing import sha256_file

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = Path(__file__).with_name("progress_board.html")
WORK = ROOT / "engineering/registry/WORK_BOARD.csv"          # who does what; Claude and Codex both keep it
TITLE = "3D sizes and progress"
FOLDER = "PROGRESS_3D"                                      # beside the layouts of a study: geometry, saved page and address of the live page
LAYOUTS = tuple(f"M{i}" for i in range(7))
EVENTS = "Gorkha", "Kobe", "Northridge", "Loma-Prieta", "Kocaeli", "Landers", "Hector-Mine", "Chi-Chi"
WHO = "Claude", "Codex", "You", "Supervisor"
WORK_STATES = "DONE", "DOING", "NEXT", "WAITING"
STAGES = dict(model="Model", gravity="Gravity", forces="ESM and MRSM", members="Members", elastic="Elastic earthquake")
NAMES = dict(COLUMN="Columns", BEAM="Beams", WALL="Shear walls", PLATE="Steel plates in the walls", COUPLING="Coupling beams", BRACE="Steel braces",
             FVD="Dampers", SLAB="Floor slab")
BANDS = (None, "Not checked yet", "#b9b8ae"), (.5, "Up to 0.50", "#cde2fb"), (.8, "0.50 to 0.80", "#86b6ef"), (.95, "0.80 to 0.95", "#3987e5"), \
        (1., "0.95 to 1.00", "#184f95"), (math.inf, "Over 1.00", "#d03b3b")
DESIGNS = "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/*/Reinforcement_Design.json"
STOREY_M = 3.8
CLEAR_M = brace_end.CLEAR_MM / 1e3
VERSION = 3                                                  # raise it when the saved building gets another form
IDLE_S = 1800                                                # the live page ends this long after the last browser window closed


def band(use):
    """Name and colour of the use of a member. [REF docs/source/components/ui/progress_board.py.md]"""
    if use is None:
        return BANDS[0][1:]
    return next(b[1:] for b in BANDS[1:] if use <= b[0])


@functools.lru_cache(maxsize=64)
def _digest(path, stamp, size):
    return sha256_file(path)


def fingerprint(path):
    """SHA-256 of a file, read again only after it changed. [REF docs/source/components/ui/progress_board.py.md]"""
    stat = Path(path).stat()
    return _digest(Path(path), stat.st_mtime_ns, stat.st_size)


# ---------------------------------------------------------------- 3D building

def _body(solid):
    place = [round(float(v), 4) for v in (*solid.centre, *solid.size)]
    if solid.tube_wall is None and tuple(solid.along) == (0., 0., 1.) and tuple(solid.across) == (1., 0., 0.):
        return place
    return place + [round(float(v), 5) for v in (*solid.along, *solid.across)] + [int(solid.tube_wall is not None)]


def size_words(section):
    """Size of a member in the same words everywhere. [REF docs/source/components/ui/progress_board.py.md]"""
    numbers = [f"{float(v):g}" for v in re.findall(r"\d+(?:\.\d+)?", section)]
    if "ribs" in section and len(numbers) >= 6:
        return f"Square tube {numbers[0]} × {numbers[1]} × {numbers[2]} mm with ribs {numbers[-2]} × {numbers[-1]} mm"
    text = " × ".join(numbers) + " mm" if numbers else section
    return f"Round tube {text}" if section.startswith("CHS") else f"{text} with the plate" if "plate" in section else text


def pack(layouts):
    """The parts of every layout as short rows: kind, key, storey, size and solids. Parts equal in all layouts are sent once.

    [REF docs/source/components/ui/progress_board.py.md]
    """
    rows = {name: {p.key: [p.kind, p.key, p.level, size_words(p.section), [_body(s) for s in p.bodies]] for p in parts} for name, parts in layouts.items()}
    first = next(iter(rows.values()), {})
    same = [key for key, row in first.items() if all(other.get(key) == row for other in rows.values())]
    return dict(common=[first[key] for key in same], own={name: [row for key, row in found.items() if key not in set(same)] for name, found in rows.items()})


def _parts(root):
    """Building elements of one saved layout, whatever its brace size. The case itself is checked while it is read."""
    from components.model.damper_hosts import review_path
    from components.nonlinear_time_history.wall_steel_plates import PROPERTY
    from components.ui import r90_revit as rev
    from components.ui.opensees_studio_case import load_case

    case = load_case(root)
    review = review_path(case.root, case.model_sha256)
    legs = len(json.loads(review.read_bytes()).get("proposed", [])) if review.is_file() else 0
    plates = {s["properties"].get(PROPERTY) for s in case.payload["shells"]} - {None, 0}
    parts = list(rev.members(case, layout=dict(legs=legs), plate=next(iter(plates), .001)))
    return case, [p for p in parts if p.kind != "PLATE" or plates]


# ---------------------------------------------------------------- use of every member

def _bars(count, size):
    return f"{count:g} × {size:g} mm"


def _layer(bars):
    return _bars(bars[0], bars[1]) + (f" in {bars[2]:g} rows" if bars[2] > 1 else "")


def member_uses(design, frames, parts):
    """{part key: [highest use, words about its bars or force]} from one saved member design. [REF docs/source/components/ui/progress_board.py.md]"""
    found = {}

    def add(key, use, text):
        if key not in found or use > found[key][0]:
            found[key] = [round(float(use), 4), text]

    for row in design.get("beams", ()):
        hoops = row["hoops"]
        text = f"Top {_layer(row['top'])}, bottom {_layer(row['bottom'])}, links {hoops['hoop_mm']:g} mm"
        for segment in row["segments"]:
            add("F" + str(frames[segment]["object"]), row["use"], text)
    for row in design.get("columns", ()):
        add("F" + str(frames[row["segment"]]["object"]), row["use"], f"{_bars(row['bars'], row['bar_mm'])}, links {row['hoops']['hoop_mm']:g} mm")
    for row in design.get("braces", ()):
        add("F" + str(row["brace"]), row["use"], f"Push {row['compression_kN']:,.0f} kN, pull {row['tension_kN']:,.0f} kN")
    for row in design.get("slabs", ()):
        add("S" + str(row["slab"]), row["use"], "Slab check")
    for row in design.get("walls", ()):
        axis, line, low, start = re.match(r"([XY])([\d.]+)_Z([\d.]+)-[\d.]+_[XY]([\d.]+)-", row["pier"]).groups()
        code = f"{int(float(low) / STOREY_M + 1e-6) + 1:02d}-{axis}{float(line):g}-{float(start):g}"
        text = f"End bars {_bars(*row['end_bars'])} over {row['end_zone_mm']:g} mm, horizontal {row['horizontal_bars'][0]:g} mm at {row['horizontal_bars'][1]:g} mm"
        for kind in "WP":
            add(kind + code, row["use"], text)
    beams = {}
    for row in design.get("coupling_beams", ()):
        line, low, start = map(float, re.match(r"X([\d.]+)_Z([\d.]+)_gap([\d.]+)-", row["beam"]).groups())
        beams[line, int(low / STOREY_M + 1e-6) + 1, start] = row
    keys = {p.key for p in parts}
    dampers = max((float(d["use"]) for d in design.get("dampers", ()) if d.get("use") is not None), default=None)
    for part in parts:
        if part.kind == "COUPLING":
            (x, y, _), (width, *_rest) = part.bodies[0].centre, part.bodies[0].size
            row = beams.get((round(float(y), 3), part.level, round(float(x - width / 2), 3)))
            if row:
                add(part.key, row["use"], f"Diagonal bars {_bars(*row['diagonal_bars'])} each way")
        elif part.kind == "FVD" and dampers is not None:
            add(part.key, dampers, "Highest use of all dampers of this layout")
    return {key: value for key, value in found.items() if key in keys}


def _pack_uses(uses):
    first = next(iter(uses.values()), {})
    same = {k: v for k, v in first.items() if all(other.get(k) == v for other in uses.values())}
    return dict(common=same, own={name: {k: v for k, v in found.items() if k not in same} for name, found in uses.items()})


def latest_design(root, sha):
    """Newest member design of exactly this model, or None. [REF docs/source/components/ui/progress_board.py.md]"""
    for path in sorted(Path(root).glob(DESIGNS), reverse=True):
        data = json.loads(path.read_bytes())
        if data["model_sha256"] == sha:
            return data
    return None


def connections(parts):
    """Sizes and checks of the brace ends and wall plate of a study with round braces, or None. [REF docs/source/components/ui/progress_board.py.md]"""
    tube = next((tuple(map(float, re.findall(r"\d+(?:\.\d+)?", p.section)))[:2] for p in parts if p.kind == "BRACE" and p.section.startswith("CHS")), None)
    if tube is None:
        return None
    rows = brace_end.tube_end(tube) + brace_end.embedded_plate(tube) + brace_end.wall_plate(150)
    return dict(tube=f"{tube[0]:g} × {tube[1]:g} mm", parts=brace_end.parts(tube), drawing=brace_end.drawing(tube), checks=[[r["check"], round(r["use"], 3), r["rule"]] for r in rows])


def building(study):
    """Geometry and member uses of all layouts of a study. The solids are kept until a model changes. [REF docs/source/components/ui/progress_board.py.md]"""
    study = Path(study)
    names = [n for n in LAYOUTS if (study / n / MODEL).is_file()]
    designs = [sorted((study / n).glob(DESIGNS))[-1:] for n in names]
    basis = {"version": VERSION} | {n: [fingerprint(study / n / MODEL), *(p.parent.name for p in found)] for n, found in zip(names, designs)}
    cache = study / FOLDER / "Building.json"
    if cache.is_file():
        saved = json.loads(cache.read_bytes())
        if saved["basis"] == basis:
            return saved
    parts, uses = {}, {}
    for name in names:
        case, parts[name] = _parts(study / name)
        design = latest_design(study / name, case.model_sha256)
        uses[name] = member_uses(design, case.payload["frames"], parts[name]) if design else {}
        del case
    ends = next(filter(None, map(connections, parts.values())), None)
    result = dict(basis=basis, layouts=names, geometry=pack(parts), uses=_pack_uses(uses), connections=ends)
    cache.parent.mkdir(exist_ok=True)
    atomic_json(cache, result)
    return result


# ---------------------------------------------------------------- Revit

def _step(text):
    """Text of a STEP file, where characters outside ASCII are written as codes."""
    return "".join(c if ord(c) < 128 else f"\\X2\\{ord(c):04X}\\X0\\" for c in text)


def write_revit(out, layout, parts, uses):
    """Two IFC files of one layout: coloured by part and coloured by highest use. Every member carries its size, use and bars.

    [REF docs/source/components/ui/progress_board.py.md]
    """
    from components.ui import r90_revit as rev

    files = []
    for name in ("Parts", "Use"):
        model = rev.Ifc(f"{layout}_{name}")
        styles = {}
        for _, words, colour in BANDS:
            shade = model.entity("IFCSURFACESTYLESHADING", model.entity("IFCCOLOURRGB", "$", *(rev.real(int(colour[i:i + 2], 16) / 255) for i in (1, 3, 5))))
            style = model.entity("IFCSURFACESTYLE", rev.quoted("Use: " + words), ".BOTH.", rev.listing([shade]))
            styles[words] = rev.listing([model.entity("IFCPRESENTATIONSTYLEASSIGNMENT", rev.listing([style]))])
        for part in parts:
            use, text = uses.get(part.key, (None, ""))
            words = band(use)[0]
            if name == "Use":
                model.styles[part.kind] = styles[words]
            model.add(part)
            member = model.contents[part.level][-1]
            label = lambda value: f"IFCLABEL({rev.quoted(_step(value))})"
            values = [("Size", label(size_words(part.section))), ("Storey", f"IFCINTEGER({part.level})"), ("Use band", label(words))]
            values += [("Highest use", f"IFCREAL({rev.real(use)})"), ("Bars or force", label(text))] if use is not None else []
            rows = [model.entity("IFCPROPERTYSINGLEVALUE", rev.quoted(key), "$", value, "$") for key, value in values]
            card = model.rooted("IFCPROPERTYSET", part.key + "/set", "Thesis check", "$", rev.listing(rows))
            model.rooted("IFCRELDEFINESBYPROPERTIES", part.key + "/properties", "Thesis check", "$", rev.listing([member]), card)
        text = model.finish()
        for old, new in ((f"R90_{layout}_{name}_P25.ifc", f"{layout}_{name}.ifc"), ("OpenSees R90 geometry", "OpenSees geometry"), ("'R90'", "'Thesis'"),
                         (f"'R90 {layout}_{name}'", f"'{layout} {name}'")):
            text = text.replace(old, new)
        files.append(Path(out) / f"{layout}_{name}.ifc")
        files[-1].write_text(text, encoding="ascii")
    return files


def revit(study):
    """Write the Revit files of all layouts of a study beside its page. [REF docs/source/components/ui/progress_board.py.md]"""
    study = Path(study)
    out = study / FOLDER / "Revit"
    out.mkdir(parents=True, exist_ok=True)
    found = building(study)
    files = []
    for name in found["layouts"]:
        files += write_revit(out, name, _parts(study / name)[1], {**found["uses"]["common"], **found["uses"]["own"][name]})
        print("[REVIT]", name, flush=True)
    return files


# ---------------------------------------------------------------- progress

def _alive(job):
    try:
        import psutil
        return bool(job.get("pid")) and psutil.Process(int(job["pid"])).create_time() <= job["started"] + 30
    except (ImportError, psutil.Error):
        return False


def _jobs(jobs, start):
    mine = [j for j in jobs if j["key"].startswith(start)]
    if not mine:
        return dict(state="WAITING", text="")
    states = [("RUNNING" if _alive(j) else "STOPPED") if j["status"] == "RUNNING" else j["status"] for j in mine]
    for state in ("FAILED", "STOPPED", "BLOCKED", "RUNNING"):
        if state in states:
            return dict(state="STOPPED" if state == "BLOCKED" else state, text="")
    return dict(state="DONE" if set(states) == {"DONE"} else "WAITING", text="")


def _own_forces(jobs):
    """ULS period and base shear of this layout from its own ESM run."""
    lines = " ".join(line for j in jobs if j["key"] == "COMBINATIONS_ULS" for line in j.get("results") or ())
    return ", ".join(f"{a} {float(t):.2f} s {float(v):,.0f} kN" for a, t, v in re.findall(r"\[ESM\] ([XY]) T=([\d.]+) s; V=([\d.]+) kN", lines))


@functools.lru_cache(maxsize=256)
def _design_row(path, stamp, size):
    data = json.loads(path.read_bytes())
    rows = data["summary"].values()
    return data["model_sha256"], (sum(int(r.get("not_satisfied", 0)) for r in rows), max(r["highest_use"] for r in rows if r.get("highest_use") is not None))


def _newest(root, sha):
    """Members over the limit and highest use of the newest design of this model. Each file is read once."""
    for path in sorted(root.glob(DESIGNS), reverse=True):
        stat = path.stat()
        model, row = _design_row(path, stat.st_mtime_ns, stat.st_size)
        if model == sha:
            return row
    return None


def stages(root):
    """{stage: state and words} of one layout. Results of an older model do not count. [REF docs/source/components/ui/progress_board.py.md]"""
    from components.linear_time_history import member_check

    root = Path(root)
    found = {key: dict(state="WAITING", text="") for key in STAGES}
    if not (root / MODEL).is_file():
        return found
    sha = fingerprint(root / MODEL)
    found["model"] = dict(state="DONE", text=sha[:8])
    run = latest_run(root)
    status = json.loads((run / STATUS).read_bytes()) if run else {}
    if status.get("model_sha256") == sha:
        found["gravity"], found["forces"] = _jobs(status["jobs"], "GRAVITY"), _jobs(status["jobs"], "COMBINATIONS")
        found["forces"]["text"] = _own_forces(status["jobs"])
    row = _newest(root, sha)
    if row:
        over, highest = row
        found["members"] = dict(state="FAIL" if over else "PASS", text=f"{over} over the limit, highest {highest:.2f}" if over else f"Highest use {highest:.2f}")
    elastic = member_check.latest(root, sha)
    if elastic:
        rows = elastic["rows"]
        over = sum(r["checked"] - r["passed"] for r in rows)
        found["elastic"] = dict(state="FAIL" if over else "PASS", text=f"{over} over the limit" if over else f"Highest use {max(r['highest_use'] for r in rows):.2f}")
    return found


@functools.lru_cache(maxsize=256)
def _peaks(path, stamp, size):
    """{brace: largest shortening in mm so far}. A line that is still being written is left out."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        head = next(reader, [])
        places = {i: h[1:].removesuffix("_extension_m") for i, h in enumerate(head) if h.endswith("_extension_m")}
        low = dict.fromkeys(places, 0.)
        for row in reader:
            if len(row) == len(head):
                for i in places:
                    low[i] = min(low[i], float(row[i]))
    return {places[i]: -1e3 * v for i, v in low.items()}


def brace_peak(folder):
    """Highest use of the brace shortening so far and its brace, or two times None. [REF ANSI/AISC 342-22 Table C3.4, pp. 38-39; docs/source/components/ui/progress_board.py.md]"""
    best = None, None
    for path in Path(folder).glob("NONLINEAR_RC/*/Brace_History.csv"):
        listed = path.with_name("Buckling_Braces.json")
        if not listed.is_file():
            continue
        stat = path.stat()
        short = _peaks(path, stat.st_mtime_ns, stat.st_size)
        for brace in json.loads(listed.read_bytes())["braces"]:
            limit = deformation_limits(brace, CLEAR_M)
            use = max(0., short.get(str(brace["source"]), 0.) - limit["buckling_mm"]) / limit["shortening_mm"]
            if best[0] is None or use > best[0]:
                best = use, str(brace["source"])
    return best


def earthquakes(study):
    """One row for the newest nonlinear run of every layout and earthquake. [REF docs/source/components/ui/progress_board.py.md]"""
    words = {"SHORT TRIAL": "DONE", "FULL RECORD": "DONE", "ADVANCING": "RUNNING", "UNKNOWN": "RUNNING", "STUCK ON ONE STEP": "SLOW"}
    rows = {}
    for folder in sorted(Path(study).glob("M[0-6]/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*"), key=lambda p: p.stat().st_mtime):
        if not folder.is_dir():
            continue
        found = run_health.describe(folder)
        if found.get("model", "Fully nonlinear") != "Fully nonlinear" or not found["event"]:
            continue
        reached, target = found["reached_s"], found["target_s"]
        numbers = isinstance(reached, (int, float)) and isinstance(target, (int, float)) and target > 0
        use, member = brace_peak(folder)
        event = found["event"].replace(" ", "-")
        rows[found["layout"], event] = dict(
            layout=found["layout"], event=event, state=words.get(found["state"], "STOPPED"), part=round(min(1., reached / target), 3) if numbers else None,
            reached_s=reached if numbers else None, target_s=target if numbers else None, brace=None if use is None else round(use, 3), member=member)
    return list(rows.values())


def work():
    """The shared list of who does what. [REF docs/source/components/ui/progress_board.py.md]"""
    with WORK.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def state(study):
    """Everything on the page that changes while work goes on. [REF docs/source/components/ui/progress_board.py.md]"""
    study = Path(study)
    files = sorted((study / FOLDER / "Revit").glob("*.ifc"))
    return dict(read=datetime.now().strftime("%d %B %Y, %H:%M:%S"), revit=[p.name for p in files], stages={n: stages(study / n) for n in LAYOUTS}, runs=earthquakes(study), work=work())


# ---------------------------------------------------------------- page

def page(saved=None, studies=()):
    """The complete page. ``saved`` puts all data into the file, otherwise the page asks the live address. [REF docs/source/components/ui/progress_board.py.md]"""
    from components.ui.r90_revit import COLOUR

    look = dict(kinds={k: [NAMES[k], "#" + "".join(f"{round(255 * v):02x}" for v in COLOUR[k])] for k in NAMES}, bands=[[b[0] if b[0] != math.inf else 1e9, *b[1:]] for b in BANDS],
                stages=STAGES, events=EVENTS, studies=list(studies))
    show = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return TEMPLATE.read_text(encoding="utf-8").replace("/*LOOK*/null", show(look)).replace("/*SAVED*/null", show(saved))


def snapshot(study):
    """All data of one study for a saved page. [REF docs/source/components/ui/progress_board.py.md]"""
    return dict(study=Path(study).name, state=state(study), **{k: v for k, v in building(study).items() if k != "basis"})


def save(study):
    """Write the page as one file that opens without a server. [REF docs/source/components/ui/progress_board.py.md]"""
    path = Path(study) / FOLDER / "Progress_3D.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(page(snapshot(study)), encoding="utf-8")
    return path


def _read(kind, study):
    if kind == "state":
        return state(study)
    return dict(study=Path(study).name, **{k: v for k, v in building(study).items() if k != "basis"})


class Server(ThreadingHTTPServer):
    """Live page for this computer only. [REF docs/source/components/ui/progress_board.py.md]"""
    daemon_threads = True

    def __init__(self, studies, read=_read, port=0):
        self.studies, self.read, self.used, self.lock = dict(studies), read, time.monotonic(), threading.Lock()
        super().__init__(("127.0.0.1", port), _Handler)


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        address = urlsplit(self.path)
        if host not in ("127.0.0.1", "localhost") or address.path not in ("/", "/state", "/building"):
            self.send_error(404)
            return
        self.server.used = time.monotonic()
        try:
            if address.path == "/":
                body, kind = page(studies=self.server.studies), "text/html"
            else:
                roots = list(self.server.studies.values())
                number = int(parse_qs(address.query).get("study", ["0"])[0])
                with self.server.lock:                       # one reader at a time keeps the memory low
                    body, kind = json.dumps(self.server.read(address.path[1:], roots[number])), "application/json"
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            body, kind = json.dumps(dict(error=f"{type(error).__name__}: {error}"[:300])), "application/json"
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


def serve(folders, *, browser=True):
    """Show the live page until no browser window asked for it for a while. [REF docs/source/components/ui/progress_board.py.md]"""
    app = Server({Path(s).name: Path(s).resolve(strict=True) for s in folders})
    address = f"http://127.0.0.1:{app.server_port}/"
    print("[OPEN]", address, flush=True)
    threading.Thread(target=app.serve_forever, daemon=True).start()
    if browser:
        webbrowser.open(address)
    try:
        while time.monotonic() - app.used < IDLE_S:
            time.sleep(5)
    except KeyboardInterrupt:
        pass
    app.shutdown()
    app.server_close()


def studies(study, most=8):
    """The study and up to ``most`` others beside it, newest first. [REF docs/source/components/ui/progress_board.py.md]"""
    study = Path(study).resolve()
    others = {}
    for folder in study.parent.iterdir():
        models = [folder / n / MODEL for n in LAYOUTS[:2]]
        if folder != study and all(m.is_file() for m in models):
            others[folder] = max(m.stat().st_mtime for m in models)
    return [study, *sorted(others, key=others.get, reverse=True)[:most]]


def start(study, python=None, popen=subprocess.Popen):
    """Open the live page of a study from a button of the GUI or a Studio. [REF docs/source/components/ui/progress_board.py.md]"""
    return popen([str(python or sys.executable), "-m", "components.ui.progress_board", str(study)], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main(argv=None):
    """Command line. [REF docs/source/components/ui/progress_board.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("study", type=Path, help="folder that holds M0 to M6. The other studies beside it are offered in a list")
    parser.add_argument("--save", action="store_true", help="write the page as one file and stop")
    parser.add_argument("--revit", action="store_true", help="write the Revit files of all layouts and stop")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    if args.revit:
        revit(args.study)
    if args.save:
        print("[OUTPUT]", save(args.study))
    if args.save or args.revit:
        return 0
    serve(studies(args.study), browser=not args.no_browser)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
