"""Verify all accepted M6 opening histories before exposing channels to the display.

[REF m6_opening_history.py] [REF components/model/lintel_beam_hinge.py]
"""

import csv
import json
import math
from pathlib import Path

if __package__:
    from .m6_committed_summary import IncompleteTail, rows
    from .m6_device_records import EPS, MAPPING, _clock
    from .m6_opening_history import HISTORY_FILE
    from .m6_step_compare import digest, require
else:
    from m6_committed_summary import IncompleteTail, rows
    from m6_device_records import EPS, MAPPING, _clock
    from m6_opening_history import HISTORY_FILE
    from m6_step_compare import digest, require

RECORDER = Path(__file__).resolve().with_name("m6_opening_history.py")
FIELDS = (
    "time_s",
    "object",
    "story",
    "bay",
    "tag",
    "node_i",
    "node_j",
    "slip_m",
    "shear_kN",
    "signed_work_kJ",
    "slip_reversal",
    "tangent_kN_per_m",
)
DECLARATION = ("opening_history_file", "opening_recorder_sha256")


def _read(path):
    return json.loads(path.read_bytes())


def _inventory(folder, scope):
    source = folder / "M6_Coupling_Research_Demand.json"
    demand = _read(source)
    mapping = _read(folder / MAPPING)
    gauge = _read(folder / "Failure_Window_Gauges.json")
    require(
        scope["input_sha256"] == digest(source)
        and demand["model_data_sha256"] == scope["model_sha256"]
        and demand["header_attachment"] == scope["header_attachment"] == "SHARED_NODES"
        and scope["shear_hinges"] == len(demand["lintels"]) == 100,
        "Expected the 100 shared M6 openings",
    )
    expected = {}
    for index, item in enumerate(demand["lintels"], 1):
        obj = item["object"]
        tags = mapping["AREA:" + obj]
        tag = 9000000 + 3 * index
        story = item["story"]
        level = int(story.removeprefix("Story"))
        require(
            obj not in expected
            and len(tags) == 9
            and tags[:3] == [tag - 2, tag - 1, tag]
            and story == f"Story{level}"
            and 1 <= level <= 25
            and item["bay"],
            "Changed opening identity or native element order",
        )
        expected[obj] = (story, item["bay"], tag, level)
    require(
        expected["829"][2] == 9000084
        and expected["474"][2] == gauge["spandrel_474_hinge"],
        "Missing M6 reference springs",
    )
    return expected, gauge["hinge_nodes"]


def _header(obj, info, node_i, node_j):
    story, bay, tag, level = info
    return {
        "label": f"{obj} · {story} · {bay}",
        "object": obj,
        "story": story,
        "level": level,
        "bay": bay,
        "tag": tag,
        "node_i": node_i,
        "node_j": node_j,
        "shear_kN": [],
        "slip_mm": [],
        "tangent_kN_per_m": [],
        "work_kJ": [],
        "slip_reversal": [],
    }


def _append(header, row, previous):
    slip, shear, work, tangent = map(float, (row[7], row[8], row[9], row[11]))
    require(
        all(map(math.isfinite, (slip, shear, work, tangent, 1000 * slip))),
        "Nonfinite opening response",
    )
    last, force, total, prior = previous or (slip, shear, 0.0, 0.0)
    delta = slip - last
    total += 0.5 * (force + shear) * delta
    reversal = int(delta * prior < 0)
    require(
        math.isclose(work, total, rel_tol=1e-10, abs_tol=1e-10)
        and row[10] == str(reversal),
        "Inconsistent signed opening work or slip reversal",
    )
    header["slip_mm"].append(1000 * slip)
    header["shear_kN"].append(shear)
    header["work_kJ"].append(work)
    header["slip_reversal"].append(reversal)
    header["tangent_kN_per_m"].append(tangent)
    return slip, shear, total, delta or prior


def read_headers(folder: Path, times: list[float]) -> list[dict]:
    """Return [] for undeclared older runs. Otherwise require 100 synchronized series."""
    folder = Path(folder).resolve()
    p = _read(folder / "Progress.json")
    assembly = _read(folder / "Native_Assembly_And_Gravity.json")
    trial = p.get("step_trial") or {}
    original = assembly.get("step_trial") or {}
    # Fitted runs bind the recorder by file digest in both scopes.
    fitted = assembly["scope"].get("fitted_trial_sha256")
    if fitted or p["scope"].get("fitted_trial_sha256"):
        path = folder / "Trial.json"
        require(
            fitted == p["scope"].get("fitted_trial_sha256")
            and path.is_file()
            and fitted == digest(path),
            "Changed or missing fitted trial receipt",
        )
        settings = _read(path)
        require(
            all(not entry or entry == settings for entry in (trial, original)),
            "Conflicting fitted trial settings",
        )
        trial = original = settings
        p = {**p, "step_trial": settings}
    if not any(k in trial or k in original for k in DECLARATION):
        return []
    scope = assembly["scope"]
    require(
        trial == original
        and trial.get("opening_history_file") == HISTORY_FILE
        and trial.get("opening_recorder_sha256") == digest(RECORDER)
        and p["scope"] == scope
        and p["layout"] == scope["layout"] == "M6"
        and p["orientation"] == scope["orientation"] == folder.name[:2] in ("XY", "YX")
        and scope["motion"]["event"] == "Kobe"
        and assembly["gravity"]["gravity_frozen"] is True,
        "Invalid M6 opening recorder identity",
    )
    require(
        times
        and times[0] == 0
        and all(map(math.isfinite, times))
        and 0 <= times[-1] <= p["accepted_s"] + EPS <= 40.94 + 2 * EPS,
        "Invalid opening clock",
    )
    with (folder / "Committed_Iterations.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        clock = list(_clock(rows(f), p, times[-1]))
    require(
        len(times) == len(clock)
        and all(abs(x - y) <= EPS for x, y in zip(times, clock, strict=True)),
        "Opening histories require every accepted time",
    )
    expected, anchor = _inventory(folder, scope)
    channels = []
    last = [None] * 100
    identities = []
    # One duplicate J node per opening in assembly order, anchored at the 474 gauge.
    duplicate_base = anchor[1] - (expected["474"][2] - 9000000) // 3
    with (folder / HISTORY_FILE).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader((line for line in f if line.endswith("\n")), strict=True)
        require(
            next(reader, None) == list(FIELDS), "Missing or changed opening columns"
        )
        for t in clock:
            for pos, (obj, info) in enumerate(expected.items()):
                row = next(reader, None)
                if row is None:
                    raise IncompleteTail(f"Incomplete opening batch at {t:g} s")
                require(
                    len(row) == len(FIELDS) and abs(float(row[0]) - t) <= EPS,
                    f"Opening sample clock or width differs at {t:g} s",
                )
                if not t:
                    i, j = map(int, row[5:7])
                    require(
                        0 < i <= duplicate_base
                        and j == duplicate_base + pos + 1
                        and (obj != "474" or [i, j] == anchor),
                        "Wrong opening node pair",
                    )
                    identities.append(
                        [obj, info[0], info[1], str(info[2]), str(i), str(j)]
                    )
                    channels.append(_header(obj, info, i, j))
                require(
                    row[1:7] == identities[pos], f"Opening inventory changed at {t:g} s"
                )
                last[pos] = _append(channels[pos], row, last[pos])
            if not t:
                require(
                    len({d["node_i"] for d in channels}) == 100,
                    "Duplicate opening station",
                )
        extra = next(reader, None)
        require(
            extra is None or (extra and float(extra[0]) > times[-1] + EPS),
            "Extra opening rows",
        )
    return channels
