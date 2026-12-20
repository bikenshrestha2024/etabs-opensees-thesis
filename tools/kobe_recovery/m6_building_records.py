"""Read aligned M6 accepted-state building, storey and support histories."""

import hashlib
import json
import math
import mmap
from contextlib import ExitStack
from pathlib import Path

EPS = 1e-8
MODEL = "model/OpenSees_Complete_Model_Data_V118.json"
REACTIONS = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
BUILDING = (
    "roof_X_m",
    "roof_Y_m",
    "max_drift_X",
    "max_drift_Y",
    *("base_" + k for k in REACTIONS),
)
GROUND = ("ag_X_m_s2", "ag_Y_m_s2")
FLOOR = (
    "UX_m",
    "UY_m",
    "RZ_rad",
    "relative_vel_X_m_s",
    "relative_vel_Y_m_s",
    "relative_accel_X_m_s2",
    "relative_accel_Y_m_s2",
    "absolute_accel_X_m_s2",
    "absolute_accel_Y_m_s2",
    "drift_X",
    "drift_Y",
    "interstorey_RZ_rad",
)
POSITION = ("storey", "master_tag", "master_X_m", "master_Y_m", "master_Z_m")
COMMITTED = (
    "dt_s",
    "iterations",
    "failed_attempts",
    "bisections",
    "rollback_recoveries",
    "tolerance",
)


def _require(ok, field):
    if not ok:
        raise ValueError(f"Invalid M6 {field}")


def _same(a, b):
    return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)


def _plan(masters, nodes):
    """Only advertise lever arms supported by every registered slave group."""
    for master in masters:
        ids = master.get("slave_node_tags")
        if (
            not isinstance(ids, list)
            or not ids
            or not all(type(i) is int for i in ids)
            or len(set(ids)) != len(ids)
        ):
            return None
        points = [nodes.get(str(i)) for i in ids]
        z = master["master_xyz"][2]
        if any(
            not isinstance(p, list)
            or len(p) != 3
            or p[2] != z
            or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in p)
            for p in points
        ):
            return None
        x, y, _ = zip(*points, strict=True)
        if (min(x), max(x), min(y), max(y)) != (-6, 30, 0, 18):
            return None
    return [18, 9]


def _geometry(folder, scope):
    """Validate the full export hash but decode only the three geometry sections."""
    transfer = json.loads((folder / "Base_Transfer.json").read_bytes())
    with (
        (folder / MODEL).open("rb") as f,
        mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data,
    ):
        _require(
            hashlib.sha256(data).hexdigest()
            == scope["model_sha256"]
            == transfer["model"],
            "model hash",
        )

        def section(name):
            key = ('"' + name + '"').encode()
            start = data.find(key)
            _require(start >= 0, name)
            text = data[start + len(key) : start + 1_048_576].decode(
                "utf8", errors="surrogateescape"
            )
            return json.JSONDecoder().raw_decode(
                text.lstrip().removeprefix(":").lstrip()
            )[0]

        nodes, fixed, masters = map(section, ("nodes", "supports", "diaphragms"))
    tags = scope["physical_supports"]
    _require(
        len(tags) == len(set(tags)) == 32
        and sorted(tags) == sorted(transfer["anchors"])
        and fixed == {str(t): [1] * 6 for t in tags},
        "physical supports",
    )
    coords = {t: nodes[str(t)] for t in tags}
    _require(
        all(
            len(p) == 3 and p[2] == 0 and all(map(math.isfinite, p))
            for p in coords.values()
        )
        and len(set(map(tuple, coords.values()))) == 32,
        "support coordinates",
    )
    masters.sort(key=lambda r: r["storey_number"])
    ids = [r["master_tag"] for r in masters]
    _require(len(set(ids)) == len(masters) == 25, "master count")
    z = []
    for i, m in enumerate(masters, 1):
        x, y, h = m["master_xyz"]
        _require(
            m["storey_number"] == i and (x, y) == (12, 9) and _same(h, i * 3.8),
            "master geometry",
        )
        z.append(h)
    return ids, z, coords, _plan(masters, nodes)


def _rows(stack, folder, name, fields):
    # Native recorder files have a fixed header and only unquoted numbers.
    stream = stack.enter_context((folder / f"{name}.csv").open(encoding="utf-8-sig"))
    _require(
        stream.readline().rstrip("\n") == ",".join(("time_s", *fields)),
        name + " header",
    )

    def read(t=None):
        line = stream.readline()
        values = tuple(map(float, line.split(","))) if line.endswith("\n") else ()
        if len(values) != len(fields) + 1 or not all(map(math.isfinite, values)):
            raise ValueError(f"Incomplete or nonfinite {name} at {t} s")
        if t is not None and abs(values[0] - t) > EPS:
            raise ValueError(f"Clock mismatch in {name} at {t} s")
        return values

    return read


def _add(series, values):
    for column, value in zip(series.values(), values, strict=True):
        column.append(value)


def _floor_state(read, t, ag, out):
    previous = (0.0, 0.0, 0.0)
    last_z = peak_x = peak_y = 0.0
    for i, (tag, z) in enumerate(zip(out["master_tags"], out["z_m"], strict=True), 1):
        row = read(t)
        if row[1:6] != (i, tag, 12.0, 9.0, z):
            raise ValueError(f"Storey {i} identity at {t} s")
        values = row[6:]
        ux, uy, rz, _, _, ax, ay, abs_x, abs_y, dx, dy, twist = values
        h = z - last_z
        if not (_same(abs_x, ax + ag[0]) and _same(abs_y, ay + ag[1])):
            raise ValueError(f"Absolute acceleration at storey {i}, {t} s")
        if not (
            _same(dx, (ux - previous[0]) / h)
            and _same(dy, (uy - previous[1]) / h)
            and _same(twist, rz - previous[2])
            and (t != 0 or (ux, uy, rz) == (0.0, 0.0, 0.0))
        ):
            raise ValueError(f"Drift or twist at storey {i}, {t} s")
        _add(out["levels"][i], values)
        previous, last_z = values[:3], z
        peak_x, peak_y = max(peak_x, abs(dx)), max(peak_y, abs(dy))
    return previous[0], previous[1], peak_x, peak_y


def _base_state(read, t, out):
    rows = {}
    for _ in range(32):
        _, tag, *actions = read(t)
        if tag not in out["supports"] or tag in rows:
            raise ValueError(f"Support identity at {t} s")
        _add(out["supports"][tag], actions)
        x, y, _ = out["support_xyz_m"][tag]
        fx, fy, fz, mx, my, mz = actions
        x, y = x - 12, y - 9
        rows[tag] = fx, fy, fz, mx + y * fz, my - x * fz, mz + x * fy - y * fx
    result = tuple(map(math.fsum, zip(*rows.values(), strict=True)))
    _require(all(map(math.isfinite, result)), "base resultant")
    return result


def read_building(folder: Path, end: float) -> dict:
    """Read gravity through one committed end, including substeps and signed raw reactions."""
    progress = json.loads((folder / "Progress.json").read_bytes())
    scope = progress["scope"]
    motion = scope["motion"]
    _require(
        progress["layout"] == scope["layout"] == "M6"
        and progress["orientation"] == scope["orientation"] in ("XY", "YX")
        and motion["event"] == "Kobe"
        and motion["runtime_dt_s"] == 0.01
        and motion["acceleration_source_units"] == "g"
        and motion["opensees_path_unit_factor"] == 9.81
        and motion["additional_spectral_scale"] == 1,
        "scope or acceleration units",
    )
    assembly = json.loads((folder / "Native_Assembly_And_Gravity.json").read_bytes())
    gravity = assembly["gravity"]
    _require(
        assembly["scope"] == scope and gravity["gravity_frozen"] is True,
        "assembly or frozen gravity",
    )
    accepted = progress["accepted_s"]
    _require(0 <= end <= accepted + EPS <= 40.94 + 2 * EPS, "end time")
    ids, z, coords, widths = _geometry(folder, scope)
    out = {
        "time_s": [],
        "master_tags": ids,
        "z_m": z,
        "support_xyz_m": coords,
        "plan_half_widths_m": widths,
        "building": {k: [] for k in BUILDING},
        "ground": {k: [] for k in GROUND},
        "levels": {i: {k: [] for k in FLOOR} for i in range(1, 26)},
        "supports": {i: {k: [] for k in REACTIONS} for i in coords},
    }
    with ExitStack() as stack:
        committed = _rows(stack, folder, "Committed_Iterations", COMMITTED)
        building = _rows(stack, folder, "Building_History", BUILDING[:-3])
        ground = _rows(stack, folder, "Ground_Acceleration", GROUND)
        floor = _rows(stack, folder, "Storey_Centre_History", (*POSITION, *FLOOR))
        reactions = _rows(
            stack, folder, "Physical_32_Reactions", ("support_tag", *REACTIONS)
        )
        t = 0.0
        while True:
            summary = building(t)[1:]
            if t == 0:
                _require(
                    summary[-1] > 0
                    and _same(summary[-1], gravity["support_vertical_reaction_kN"]),
                    "initial gravity reaction",
                )
            ag = ground(t)[1:]
            roof = _floor_state(floor, t, ag, out)
            base = _base_state(reactions, t, out)
            _require(
                all(_same(a, b) for a, b in zip(summary[:4], roof, strict=True)),
                f"roof or peak drift at {t} s",
            )
            _require(
                all(
                    abs(a - b) <= 1e-7
                    for a, b in zip(summary[4:], base[:3], strict=True)
                ),
                f"base force sum at {t} s",
            )
            out["time_s"].append(t)
            _add(out["ground"], ag)
            _add(out["building"], (*summary, *base[3:]))
            if abs(t - end) <= EPS:
                break
            next_t, dt, *_ = committed()
            _require(
                0 < dt <= 0.01 + EPS
                and t < next_t <= end + EPS
                and abs(next_t - t - dt) <= EPS,
                f"committed step or unaligned end after {t} s",
            )
            t = next_t
    count = len(out["time_s"])
    _require(
        count <= progress["accepted_states"]
        and (abs(t - accepted) > EPS or count == progress["accepted_states"]),
        "accepted state count",
    )
    return out
