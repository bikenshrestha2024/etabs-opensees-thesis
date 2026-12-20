"""Read synchronized native M6 damper and building energy histories, without a solver.

[REF components/nonlinear_time_history/device_recording.py _sample_on_axis]
[REF components/nonlinear_time_history/energy_balance.py EnergyBalanceRecorder]
[REF m6_device_records.py.md]
"""

import json
import math
from functools import lru_cache
from pathlib import Path

if __package__:
    from .m6_checks import piston_mm, selected
    from .m6_committed_summary import rows
    from .m6_step_compare import digest, number, require, take
else:
    from m6_checks import piston_mm, selected
    from m6_committed_summary import rows
    from m6_step_compare import digest, number, require, take

ENERGY = (
    "input_kJ",
    "gravity_work_kJ",
    "kinetic_kJ",
    "rayleigh_kJ",
    "strain_hysteretic_kJ",
    "device_kJ",
    "sum_kJ",
    "error_kJ",
    "relative_error",
)
DERIVED = (
    "integrated_device_kJ",
    "stored_kJ",
    "dissipated_kJ",
    "device_work_difference_kJ",
)
SERIES = (
    "force_kN",
    "link_mm",
    "piston_mm",
    "velocity_m_s",
    "piston_velocity_m_s",
    "work_kJ",
    "stored_kJ",
    "dissipated_kJ",
)
EPS = 1e-9
MODEL = "model/OpenSees_Complete_Model_Data_V118.json"
MAPPING = "model/OpenSees_Complete_Element_Map_V118.json"
# Same M6 grid as m6_level_layout, without importing its model-analysis dependencies.
GRID_X = dict(zip(range(-6, 31, 6), "ABCDFGH"))
GRID_Y = dict(zip(range(0, 19, 6), "2345"))


def _read(path):
    return json.loads(path.read_bytes())


def _revision(path):
    s = path.stat()
    return s.st_ino, s.st_size, s.st_mtime_ns


@lru_cache(maxsize=8)
def _geometry(path, revision, expected):
    """Cache only the validated brace subset of the immutable model."""
    require(digest(path) == expected, "Changed native M6 model")
    # The compact V118 format puts nodes and frames before the large shell array.
    # Fall back to the full decoder for other serializations.
    with path.open("rb") as stream:
        first, marker, _ = stream.read(4 * 1024**2).partition(b',"shells":')
        if marker and b'"frames":' in first and b'"nodes":' in first:
            data = json.loads(first + b"}")
        else:
            stream.seek(0)
            data = json.load(stream)
    result = {}
    for frame in data["frames"]:
        if frame["category"] != "BRACE":
            continue
        key = frame["object"]
        nodes = tuple(frame["nodes"])
        require(key not in result and len(nodes) == 2, "Duplicate or invalid brace")
        result[key] = (nodes, tuple(tuple(data["nodes"][str(n)]) for n in nodes))
    require(_revision(path) == revision, "M6 model changed during inspection")
    return result


def _bay(a, b, dim):
    x, y, _ = a
    u, v, _ = b
    require(
        x in GRID_X and u in GRID_X and y in GRID_Y and v in GRID_Y,
        "Device outside M6 grid",
    )
    if dim == 0:
        return GRID_Y[y] + "-" + GRID_X[min(x, u)] + GRID_X[max(x, u)]
    return GRID_X[x] + "-" + GRID_Y[min(y, v)] + GRID_Y[max(y, v)]


def _schedule(folder, scope, damping):
    assignment = _read(folder / "Native_Device_Assignment.json")
    root = next((p for p in folder.parents if p.name == "M6_Edge_Kobe"), None)
    require(root is not None, "Missing M6 case root")
    sizing = root / (
        "Load_Path/SharedSizing"
        if scope.get("header_attachment") == "SHARED_NODES"
        else "Sizing"
    )
    plan = _read(sizing / "Plan.json")
    screen = selected(sizing, plan, digest)
    tags = {r["tag"] for r in assignment["links"]}
    require(
        assignment["layout"] == "M6"
        and assignment["model_sha256"] == scope["model_sha256"] == screen["model"]
        and assignment["workbook_sha256"] == screen["source"]
        and assignment["links"] == plan["links"]
        and assignment["selected"] == screen["groups"]
        and assignment["active"] == len(tags) == len(assignment["links"]) == 40
        and sorted(tags)
        == sorted(scope["active_fvd_tags"])
        == sorted(damping["active_fvd_tags"]),
        "Changed M6 damper assignment or sizing",
    )
    model = folder / MODEL
    braces = _geometry(model, _revision(model), scope["model_sha256"])
    mapping = _read(folder / MAPPING)
    devices = {}
    locations = set()
    for link in sorted(
        assignment["links"], key=lambda r: (r["level"], r["group"], r["tag"])
    ):
        tag, frame, level = link["tag"], link["source_frame"], link["level"]
        nodes, points = braces[frame]
        a, b = points
        dim = "XY".index(link["axis"])
        pair = "A" if a[dim] < b[dim] else "B"
        location = (level, link["axis"], link["bay"], pair)
        require(
            location not in locations
            and link["pair"] == pair
            and link["bay"] == _bay(a, b, dim)
            and tag == link["solver_tag"]
            and mapping["FRAME:" + frame] == [tag]
            and list(nodes) == link["nodes"]
            and all(
                math.isclose(point[2], 3.8 * storey, abs_tol=EPS)
                for point, storey in ((a, level - 1), (b, level))
            )
            and all(
                math.dist(point[:2], xy) < EPS
                for point, xy in zip(points, link["plan_chord"], strict=True)
            )
            and abs(abs(b[dim] - a[dim]) - 6) < EPS
            and abs(b[1 - dim] - a[1 - dim]) < EPS
            and abs(1000 * math.dist(a, b) - link["chord_mm"]) < 1e-5,
            f"Wrong M6 device geometry at {frame}",
        )
        locations.add(location)
        card = assignment["selected"][link["group"]]
        require(
            (card["Cd"], card["alpha"]) == (5471, 0.4)
            and card["K"] == 362478.46104403114,
            "Expected nominal M6 Maxwell parameters",
        )
        devices[tag] = {
            **{
                k: link[k]
                for k in (
                    "tag",
                    "source_frame",
                    "nodes",
                    "bay",
                    "pair",
                    "axis",
                    "level",
                    "group",
                )
            },
            "xyz_m": [list(point) for point in points],
            **{
                k: card[k]
                for k in ("K", "Cd", "alpha", "force_limit_kN", "travel_limit_mm")
            },
            **{k: [] for k in SERIES},
        }
    return devices


def _sample(d, row, t):
    require(
        row["source_frame"] == d["source_frame"]
        and row["device_kind"] == "FVD"
        and row["force_response_type"] == "basicForce"
        and row["sign_convention"] == "UNVERIFIED"
        and row["qualification"] == "DEMAND_ONLY",
        f"Changed device source or response at {t:g} s",
    )
    f = number(row, "signed_force_kN")
    u = number(row, "relative_displacement_m")
    v = number(row, "relative_velocity_m_s")
    work = 0.0
    if d["force_kN"]:
        work = d["work_kJ"][-1] + 0.5 * (d["force_kN"][-1] + f) * (
            u - d["link_mm"][-1] / 1000
        )
    else:
        require(f == u == v == 0.0, "Nonzero M6 device baseline")
    stored = 0.5 * f * f / d["K"]
    speed = math.copysign((abs(f) / d["Cd"]) ** (1 / d["alpha"]), f)
    for key, value in zip(
        SERIES,
        (f, 1000 * u, piston_mm(u, f, d["K"]), v, speed, work, stored, work - stored),
        strict=True,
    ):
        if not math.isfinite(value):
            raise ValueError(f"Invalid device value {key}")
        d[key].append(value)
    return work, stored


def _energy(result, row, work, stored, peak):
    r = {k: number(row, k) for k in ENERGY}
    require(
        result["input_kJ"] or not any(r.values()), "Nonzero accepted energy baseline"
    )
    peak = max(peak, abs(r["input_kJ"]))
    total = (
        r["kinetic_kJ"] + r["rayleigh_kJ"] + r["strain_hysteretic_kJ"] + r["device_kJ"]
    )
    gap = r["input_kJ"] + r["gravity_work_kJ"] - r["sum_kJ"]
    ratio = abs(gap) / peak if peak else 0
    require(
        math.isclose(total, r["sum_kJ"], abs_tol=1e-8)
        and math.isclose(gap, r["error_kJ"], abs_tol=1e-8)
        and math.isclose(ratio, r["relative_error"], abs_tol=1e-10),
        "Inconsistent accepted energy ledger",
    )
    difference = work - r["device_kJ"]
    require(
        math.isclose(work, r["device_kJ"], abs_tol=1e-8),
        "Device work and native element work disagree",
    )
    for k, v in r.items():
        result[k].append(v)
    for k, v in zip(DERIVED, (work, stored, work - stored, difference), strict=True):
        result[k].append(v)
    return peak


def _clock(steps, p, end):
    """Freeze a complete prefix without consuming rows after the requested sample."""
    t = 0.0
    count = 1
    failures = 0
    settings = p.get("step_trial") or {"max_iterations": 48, "tolerance": 1e-8}
    yield t
    while t < end - EPS:
        row = next(steps)
        now, dt = number(row, "time_s"), number(row, "dt_s")
        cap = settings["max_iterations"]
        if abs(dt - 0.01) < EPS:
            cap = settings.get("full_step_max_iterations", cap)
        require(
            t < now <= end + EPS
            and 0 < dt <= 0.01 + EPS
            and abs(now - t - dt) < EPS
            and 0 < int(row["iterations"]) <= cap
            and number(row, "tolerance") == settings["tolerance"]
            and failures <= int(row["failed_attempts"]) <= p["failed_attempts"],
            "Invalid accepted clock, solver test or endpoint",
        )
        t = now
        count += 1
        failures = int(row["failed_attempts"])
        yield t
    require(
        count <= p["accepted_states"]
        and (t < p["accepted_s"] - EPS or count == p["accepted_states"]),
        "Inconsistent accepted state count",
    )


def read_devices(folder: Path, end: float):
    """Return finite, JSON-ready channels for exactly one committed M6 Kobe prefix."""
    folder = Path(folder).resolve()
    p = _read(folder / "Progress.json")
    assembly = _read(folder / "Native_Assembly_And_Gravity.json")
    scope = assembly["scope"]
    require(
        p["scope"] == scope
        and p["layout"] == scope["layout"] == "M6"
        and p["orientation"] == scope["orientation"] == folder.name[:2] in ("XY", "YX")
        and p.get("step_trial") == assembly.get("step_trial")
        and scope.get("header_attachment") in (None, "SHARED_NODES")
        and assembly["gravity"]["gravity_frozen"] is True
        and scope["motion"]["event"] == "Kobe"
        and scope["motion"]["runtime_dt_s"] == 0.01
        and p["target_s"] == 40.94
        and math.isfinite(end)
        and 0 <= end <= number(p, "accepted_s") + EPS <= 40.94 + 2 * EPS,
        "Expected an accepted M6 Kobe prefix",
    )
    devices = _schedule(folder, scope, assembly["damping"])
    energy = {k: [] for k in ENERGY + DERIVED}
    time = []
    peak = 0.0
    with (
        (folder / "Committed_Iterations.csv").open(
            encoding="utf-8-sig", newline=""
        ) as steps,
        (folder / "Native_Device_History.csv").open(
            encoding="utf-8-sig", newline=""
        ) as links,
        (folder / "Accepted_Energy.csv").open(
            encoding="utf-8-sig", newline=""
        ) as ledger,
    ):
        history, energies = rows(links), rows(ledger)
        for t in _clock(rows(steps), p, end):
            time.append(t)
            seen = set()
            samples = []
            for _ in devices:
                row = take(history, t)
                tag = int(row["element_tag"])
                require(
                    tag in devices and tag not in seen,
                    f"Unknown or repeated device at {t:g} s",
                )
                seen.add(tag)
                samples.append(_sample(devices[tag], row, t))
            work, stored = map(math.fsum, zip(*samples, strict=True))
            peak = _energy(energy, take(energies, t), work, stored, peak)
    return {
        "orientation": p["orientation"],
        "end_s": time[-1],
        "time_s": time,
        "devices": list(devices.values()),
        "energy": energy,
        "max_work_difference_kJ": max(map(abs, energy["device_work_difference_kJ"])),
        "sign_convention": "UNVERIFIED",
        "qualification": "DEMAND_ONLY",
    }
