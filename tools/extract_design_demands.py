"""Collect the design actions of every beam span, column, wall, lintel, brace and support from finished analyses.

The tool only reads result tables. It needs the full gravity run (1.0D + 1.0L), the ULS response spectrum run with its six
cases and the modal time-history suite of the same model. Dead and live effects follow from the two gravity states,
G1 = D + L and G2 = D + 0.3 L: L = (G1 - G2) / 0.7 and D = G1 - L. Earthquake effects are magnitudes.

    python tools/extract_design_demands.py --model-folder M --gravity-dir G --mrsm-dir R --suite-dir T --output-dir OUT
        [--floor-check-dir F] [--damper-suites D1 D2 ...] [--damper-mrsm-dir M]

``--floor-check-dir`` holds the output of ``tools/check_rigid_floor.py``, ``--damper-suites`` the modal time-history suites of the
same building with viscous dampers (one folder per damping coefficient).

[REF docs/source/tools/extract_design_demands.py.md]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

GRAVITY = "GRAVITY_1.0D_1.0L"
SEISMIC_LIVE = 0.3                      # [REF NBC 105:2025 Table 5-1, p. 30, other occupancies]
CASES = {"EX": ("X_E0", "X_Eplus", "X_Eminus"), "EY": ("Y_E0", "Y_Eplus", "Y_Eminus")}   # scaled per 7.5, 5 % eccentricity per 5.6
RUN_VALUES = ("base_shear_X_kN", "base_shear_Y_kN", "roof_ux_m", "roof_uy_m", "drift_X", "drift_Y", "floor_acceleration_X_g", "floor_acceleration_Y_g", "support_uplift_kN")
LOADS = ("D", "L", "EX", "EY", "ETH")   # ETH: suite value of the time history divided by R_mu
R_MU = 3.5                              # [REF NBC 105:2025 Table 5-2, p. 32, dual system with RC structural walls]


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows({k: f"{v:.7g}" if isinstance(v, float) else v for k, v in row.items()} for row in rows)
    print(f"{Path(path).name}: {len(rows)} rows")


def one(folder, pattern):
    found = sorted(Path(folder).glob(pattern))
    if len(found) != 1:
        raise FileNotFoundError(f"{folder}: expected one file {pattern}, found {len(found)}")
    return found[0]


class Results:
    """The three runs, read table by table in one row order.

    [REF docs/source/tools/extract_design_demands.py.md]
    """

    def __init__(self, model, gravity, mrsm, suite):
        self.model, self.gravity, self.mrsm, self.suite = Path(model), Path(gravity), Path(mrsm), Path(suite)
        names = sorted(p.name for p in self.suite.glob("ULS_*_XY_Wall_Pier_Actions_Signed_Peaks.csv"))
        self.event = names[0].split("_XY_")[0]              # every case holds the same gravity state

    def table(self, name, channels, *, signed_peaks=None, suite=None):
        """Rows of one component table with ``{channel: {load: value}}``."""
        full = read(one(self.gravity, f"*{GRAVITY}_{name}.csv"))
        seismic = read(self.suite / f"{self.event}_XY_{signed_peaks or name}_Signed_Peaks.csv")
        history = read(self.suite / f"ULS_SUITE_{suite or name}_Statistics.csv")
        cases = {case: read(self.mrsm / f"ULS_{case}_{name}.csv") for group in CASES.values() for case in group}
        if {len(full), len(seismic), len(history)} | {len(rows) for rows in cases.values()} != {len(full)}:
            raise ValueError(f"{name}: the runs do not hold the same rows")
        out = []
        for i, row in enumerate(full):
            value = {}
            for c in channels:
                live = (float(row[c]) - float(seismic[i][f"{c}_gravity"])) / (1.0 - SEISMIC_LIVE)
                value[c] = dict(D=float(row[c]) - live, L=live, ETH=float(history[i][f"{c}_mean_abs"]),
                                **{e: max(abs(float(cases[k][i][c])) for k in group) for e, group in CASES.items()})
            out.append((row, value))
        return out


def flat(value, *, digits=4):
    return {f"{channel}_{load}": round(value[channel][load], digits) for channel in value for load in LOADS}


# --------------------------------------------------------------------------- frames

def member_states(results, count):
    """{load: (members, 2, 6)} section actions N, Vy, Vz, T, My, Mz at both ends in the order of the model frames."""
    names = ("N_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm")

    def stations(path):
        ends = defaultdict(dict)
        for row in read(path):
            if row["station_fraction"] in ("0.0", "1.0"):
                ends[int(row["solver_tag"])][row["station_fraction"]] = [float(row[n]) for n in names]
        return np.array([[ends[100001 + i]["0.0"], ends[100001 + i]["1.0"]] for i in range(count)])

    def ends(path, suffix):
        out = np.empty((count, 2, 6))
        for row in read(path):
            i = int(row["solver_tag"]) - 100001
            for j, end in enumerate("ij"):
                out[i, j, :4] = [float(row[n + suffix]) for n in names[:4]]
                out[i, j, 4:] = [float(row[f"{m}_{end}_kNm{suffix}"]) for m in ("My", "Mz")]
        return out

    full = stations(one(results.gravity, f"*{GRAVITY}_Member_Actions.csv"))
    seismic = ends(results.suite / f"{results.event}_XY_Member_End_Actions_Signed_Peaks.csv", "_gravity")
    live = (full - seismic) / (1.0 - SEISMIC_LIVE)
    state = {"D": full - live, "L": live, "ETH": ends(results.suite / "ULS_SUITE_Member_End_Actions_Statistics.csv", "_mean_abs")}
    for load, group in CASES.items():
        state[load] = np.max([np.abs(stations(results.mrsm / f"ULS_{case}_Member_Actions.csv")) for case in group], axis=0)
    return state


def beam_spans(data):
    """Chains of beam elements between two columns or walls: (storey elevation, direction, line, nodes, elements)."""
    xyz = {int(n): np.array(p, float) for n, p in data["nodes"].items()}
    supported = {n for f in data["frames"] if f["category"] == "COLUMN" for n in f["nodes"]}
    walls = {n for s in data["shells"] if s["category"] != "FLOOR" for n in s["nodes"]}
    lines = defaultdict(list)
    for i, f in enumerate(data["frames"]):
        if f["category"] == "BEAM":
            a, b = (xyz[int(n)] for n in f["nodes"])
            axis = 0 if abs(a[1] - b[1]) < 1e-6 else 1
            if axis and abs(a[0] - b[0]) > 1e-6:
                raise ValueError("A beam does not follow a grid direction")
            lines[round(a[2], 4), axis, round(a[1 - axis], 4)].append((min(a[axis], b[axis]), i, a[axis] < b[axis]))
    for (z, axis, offset), parts in sorted(lines.items()):
        chain = []
        for s, i, forward in sorted(parts):
            n0, n1 = data["frames"][i]["nodes"] if forward else data["frames"][i]["nodes"][::-1]
            chain.append((i, forward, int(n0), int(n1)))
            if int(n1) in supported or int(n1) in walls:
                yield z, "XY"[axis], offset, chain, xyz, supported
                chain = []
        if chain:
            raise ValueError("A beam line does not end at a column or a wall")


def beam_rows(data, state, levels):
    """Actions of every span at the two support faces and at the section of the largest sagging moment."""
    half = {}
    for f in data["frames"]:
        if f["category"] == "COLUMN":
            for n in f["nodes"]:
                half[int(n)] = max(half.get(int(n), 0.0), 0.5 * float(f["physical_depth_m"]))
    wall = 0.5 * max(float(s["properties"]["thickness"]) for s in data["shells"] if s["category"] != "FLOOR")
    rows = []
    for z, axis, offset, chain, xyz, supported in beam_spans(data):
        k = "XY".index(axis)
        start, end = xyz[chain[0][2]][k], xyz[chain[-1][3]][k]
        faces = [half.get(chain[0][2], wall), half.get(chain[-1][3], wall)]
        length = end - start
        # M(s) with sagging positive; the solver gives hogging positive about local y
        parts = []
        for i, forward, n0, n1 in chain:
            order = (0, 1) if forward else (1, 0)
            sign = -1.0 if forward else 1.0
            flip = {load: (sign if load in "DL" else 1.0) for load in LOADS}
            parts.append((xyz[n0][k] - start, xyz[n1][k] - start,
                          {load: (flip[load] * (state[load][i, order[0], 4]), flip[load] * (state[load][i, order[1], 4])) for load in LOADS},
                          {load: np.abs(state[load][i, 0, 2]) if load[0] == "E" else -flip[load] * state[load][i, 0, 2] * (1 if forward else 1) for load in LOADS}, i))

        def moment(s, part):
            a, b, m, _, _ = part
            return {load: m[load][0] + (m[load][1] - m[load][0]) * (s - a) / (b - a) for load in LOADS}

        def section(s, sag):
            """The larger of the two elements that meet at ``s``."""
            options = [moment(s, p) for p in parts if p[0] - 1e-9 <= s <= p[1] + 1e-9]
            sense = 1.0 if sag else -1.0
            return max(options, key=lambda m: governing(m, sense))

        row = dict(storey=levels[round(z, 3)], direction=axis, line_m=offset, from_m=round(start, 3), to_m=round(end, 3), length_m=round(length, 3),
                   face_i_m=faces[0], face_j_m=faces[1],
                   support_i="COLUMN" if chain[0][2] in supported else "WALL", support_j="COLUMN" if chain[-1][3] in supported else "WALL")
        for name, s in (("i", faces[0]), ("j", length - faces[1])):
            row.update({f"M{name}_{load}": v for load, v in section(s, False).items()})
        stations = sorted({faces[0], length - faces[1], *(p[0] for p in parts if faces[0] < p[0] < length - faces[1])})
        best = max(stations, key=lambda s: governing(section(s, True), 1.0))
        row["span_section_m"] = round(best, 3)
        row.update({f"Mspan_{load}": v for load, v in section(best, True).items()})
        for name, part in (("i", parts[0]), ("j", parts[-1])):
            row.update({f"V{name}_{load}": v for load, v in part[3].items()})
        members = [p[4] for p in parts]
        for channel, column in (("T", 3), ("N", 0)):
            values = {load: state[load][members][:, :, column] for load in LOADS}
            gravity = np.abs(values["D"] + SEISMIC_LIVE * values["L"])
            total = gravity + np.max([values[e] for e in ("EX", "EY", "ETH")], axis=0)
            m, j = np.unravel_index(total.argmax(), total.shape)
            row.update({f"{channel}_{load}": float(values[load][m, j]) for load in LOADS})
        rows.append({k_: (float(v) if isinstance(v, np.floating) else v) for k_, v in row.items()})
    return rows


def governing(m, sense):
    """Largest combined value in one sense: 1.2D+1.5L, D+0.3L+E, 0.9D+E [REF NBC 105:2025 Eq. 3.6 (1), p. 19]."""
    e = max(m["EX"], m["EY"], m["ETH"])
    return max(sense * (1.2 * m["D"] + 1.5 * m["L"]), sense * (m["D"] + SEISMIC_LIVE * m["L"]) + e, sense * 0.9 * m["D"] + e)


def column_rows(data, state, levels):
    """N, both moments and both shears of every column storey; the moment is that of the more loaded end."""
    xyz, rows = data["nodes"], []
    for i, f in enumerate(data["frames"]):
        if f["category"] != "COLUMN":
            continue
        a, b = (xyz[str(n)] for n in f["nodes"])
        row = dict(storey=levels[round(max(a[2], b[2]), 3)], x_m=round(a[0], 3), y_m=round(a[1], 3), size_mm=round(1000 * float(f["physical_depth_m"])), length_m=round(float(f["length"]), 3))
        row.update({f"N_{load}": float(state[load][i, 0, 0]) for load in LOADS})
        # local z points to global X: My belongs to sway in X, Mz to sway in Y
        for name, column in (("MX", 4), ("MY", 5)):
            value = {load: state[load][i, :, column] for load in LOADS}
            total = np.abs(value["D"] + SEISMIC_LIVE * value["L"]) + np.max([value[e] for e in ("EX", "EY", "ETH")], axis=0)
            end = int(total.argmax())
            row.update({f"{name}_{load}": float(value[load][end]) for load in LOADS})
        for name, column in (("VX", 2), ("VY", 1)):
            row.update({f"{name}_{load}": float(state[load][i, 0, column]) for load in LOADS})
        rows.append(row)
    return sorted(rows, key=lambda r: (r["size_mm"], r["x_m"], r["y_m"], r["storey"]))


# --------------------------------------------------------------------------- run

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("model-folder", "gravity-dir", "mrsm-dir", "suite-dir", "output-dir"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--floor-check-dir")
    parser.add_argument("--damper-suites", nargs="+", default=[])
    parser.add_argument("--damper-mrsm-dir", help="response spectrum run of the damper building (elongations of the first modes)")
    options = parser.parse_args(argv)
    out = Path(options.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    model_file = Path(options.model_folder) / "OpenSees_Complete_Model_Data_V118.json"
    data = json.loads(model_file.read_text(encoding="utf-8-sig"))
    levels = {round(float(g["master_xyz"][2]), 3): int(g["storey_number"]) for g in data["diaphragms"]}
    results = Results(options.model_folder, options.gravity_dir, options.mrsm_dir, options.suite_dir)
    suite = json.loads((results.suite / "ULS_Modal_LTHA_Suite.json").read_text(encoding="utf-8-sig"))

    state = member_states(results, len(data["frames"]))
    write(out / "Beam_Spans.csv", beam_rows(data, state, levels))
    write(out / "Columns.csv", column_rows(data, state, levels))

    rows = []
    for row, value in results.table("Wall_Pier_Actions", ("N_kN", "V_X_kN", "V_Y_kN", "M_X_kNm", "M_Y_kNm", "V_inplane_kN", "M_inplane_kNm")):
        rows.append(dict({k: row[k] for k in ("set", "kind", "storey", "cut", "z_m", "area_m2", "cx_m", "cy_m", "axis", "length_m", "thickness_m", "inertia_m4")}, **flat(value)))
    write(out / "Walls.csv", rows)
    rows = []
    axial = lintel_axial_force(results, suite["pairs"])
    for i, (row, value) in enumerate(results.table("Coupling_Beam_Actions", ("V_left_kN", "V_mid_kN", "V_right_kN", "M_left_kNm", "M_mid_kNm", "M_right_kNm", "rotation_rad"))):
        value["N_axial_kN"] = {load: float(axial[load][i]) for load in LOADS}
        rows.append(dict({k: row[k] for k in ("spandrel", "bay", "storey", "axis", "left_pier", "right_pier", "ln_m", "depth_m", "tw_m")}, **flat(value, digits=8)))
    write(out / "Coupling_Beams.csv", rows)
    rows = []
    for row, value in results.table("Brace_Damper_Demand", ("N_kN", "elongation_m")):
        rows.append(dict({k: row[k] for k in ("object", "family", "storey", "node_i", "node_j", "length_m", "cos_horizontal")}, **flat(value, digits=8)))
    history = read(results.suite / "ULS_SUITE_Brace_Damper_Demand_Statistics.csv")
    for row, h in zip(rows, history):
        row["velocity_m_per_s_ETH"] = float(h["axial_velocity_m_per_s_mean_abs"])
        a, b = (data["nodes"][str(row[k])] for k in ("node_i", "node_j"))
        row["bay"] = f"({a[0]:g},{a[1]:g})-({b[0]:g},{b[1]:g})"
        row["plane"] = "X" if abs(a[1] - b[1]) < 1e-6 else "Y"
    write(out / "Braces.csv", rows)
    rows = []
    for row, value in results.table("Diaphragm_Transfer", ("Fx_kN", "Fy_kN")):
        rows.append(dict({k: row[k] for k in ("floor", "z_m", "family")}, **flat(value)))
    write(out / "Diaphragm.csv", rows)
    write_supports(out, results, data)
    write_storeys(out, results, data)
    write_gravity_path(out, results)
    write_slabs(out, results, data)
    write_wall_states(out, results, suite["pairs"])
    write(out / "Suite_Runs.csv", [{k: r[k] for k in ("event", "orientation", *RUN_VALUES)} for r in read(results.suite / "ULS_Modal_LTHA_Case_Summary.csv")])
    if options.floor_check_dir:
        for name in ("Rigid_Floor_Check.csv", "Rigid_Floor_Forces.csv"):
            write(out / name, read(Path(options.floor_check_dir) / name))
    if options.damper_suites:
        write_damper_suites(out, results.suite, options.damper_suites)
        if options.damper_mrsm_dir:
            write_damper_modes(out, Path(options.damper_mrsm_dir), read(Path(options.damper_suites[0]) / "ULS_Damper_Suite.csv"))
    provenance = dict(schema="design-demands-v1", model_sha256=hashlib.sha256(model_file.read_bytes()).hexdigest(),
                      gravity=GRAVITY, seismic_live_factor=SEISMIC_LIVE, mrsm_cases=CASES,
                      loads=dict(D="dead", L="live, unfactored", EX="response spectrum X, scaled per 7.5, largest of e = 0 and +/-0.05b", EY="response spectrum Y, scaled, same",
                                 ETH="time-history suite, mean of the pair maxima, forces divided by R_mu"),
                      r_mu=suite["r_mu"], pairs=suite["pairs"], damping_ratio=suite["damping_ratio"],
                      units="kN, kN m, m, rad", signs="N tension positive; beam moments sagging positive; earthquake values are magnitudes")
    (out / "Provenance.json").write_text(json.dumps(provenance, indent=1) + "\n", encoding="utf-8")


def write_supports(out, results, data):
    """Reactions of the supported nodes."""
    names = dict(Fx_kN="F1_kN", Fy_kN="F2_kN", Fz_kN="F3_kN", Mx_kNm="M1_kNm", My_kNm="M2_kNm")
    by_node = lambda path: {int(float(r["node_tag"])): r for r in read(path)}                        # noqa: E731
    seismic = read(results.suite / f"{results.event}_XY_Support_Reactions_Signed_Peaks.csv")
    history = read(results.suite / "ULS_SUITE_Support_Reactions_Statistics.csv")
    full = by_node(results.gravity / "Gravity_Response" / "Gravity_Support_Reactions.csv")
    cases = {case: by_node(one(results.mrsm, f"ULS_{case}_Support_Reactions*.csv")) for group in CASES.values() for case in group}
    columns = {int(n) for f in data["frames"] if f["category"] == "COLUMN" for n in f["nodes"]}
    rows = []
    for s, h in zip(seismic, history):
        node = int(s["node"])
        row = dict(node=node, x_m=float(s["x_m"]), y_m=float(s["y_m"]), member="COLUMN" if node in columns else "WALL")
        for name, spectrum_name in names.items():
            total = float(full[node][name])
            live = (total - float(s[f"{name}_gravity"])) / (1.0 - SEISMIC_LIVE)
            row.update({f"{name}_D": total - live, f"{name}_L": live, f"{name}_ETH": float(h[f"{name}_mean_abs"])})
            row.update({f"{name}_{load}": max(abs(float(cases[k][node][spectrum_name])) for k in group) for load, group in CASES.items()})
        rows.append(row)
    write(out / "Supports.csv", rows)


def lintel_axial_force(results, pairs):
    """{load: values} axial force of every lintel, tension positive: the mean of its two faces.

    The rigid floor holds the top edge of a lintel, also at mid-span, so the shell elements left and right of mid-span carry
    axial forces that differ by the force which the floor takes. Only their mean passes from pier to pier. The spectrum value
    combines the signed modal means (CQC, scaled per NBC 105:2025 7.5). The time-history value acts at the instant of the
    largest shear (mean of the pairs, larger orientation and sense).
    """
    name, faces = "Coupling_Beam_Actions", ("N_left_kN", "N_right_kN")

    def mean(row, suffix=""):
        return 0.5 * sum(float(row[f + suffix]) for f in faces)
    full = np.array([mean(r) for r in read(one(results.gravity, f"*{GRAVITY}_{name}.csv"))])
    seismic = np.array([mean(r, "_gravity") for r in read(results.suite / f"{results.event}_XY_{name}_Signed_Peaks.csv")])
    live = (full - seismic) / (1.0 - SEISMIC_LIVE)
    out = {"D": full - live, "L": live}
    for load, group in CASES.items():
        largest = []
        for case in group:
            keys = list(read(results.mrsm / f"ULS_{case}_{name}.csv")[0])
            left, right = (keys.index(f) - keys.index("V_left_kN") for f in faces)                      # channel order of the archive
            with np.load(results.mrsm / f"ULS_{case}_Modal_Component_Values.npz") as archive:
                modal, rho, scale = archive["coupling_beam"], archive["cqc_correlation"], float(archive["force_scale"])
            check = np.sqrt((rho @ modal[..., left] * modal[..., left]).sum(axis=0)) * scale
            written = np.array([float(r[faces[0]]) for r in read(results.mrsm / f"ULS_{case}_{name}.csv")])
            if not np.allclose(check, np.abs(written), rtol=1e-4, atol=0.01):
                raise ValueError(f"{case}: the modal archive does not reproduce {faces[0]}")
            value = 0.5 * (modal[..., left] + modal[..., right])
            largest.append(np.sqrt((rho @ value * value).sum(axis=0)) * scale)
        out[load] = np.max(largest, axis=0)
    order = {(r["spandrel"], r["storey"]): i for i, r in enumerate(read(one(results.gravity, f"*{GRAVITY}_{name}.csv")))}
    chosen = [{} for _ in order]
    for pair in pairs:
        stem = "ULS_" + "".join(c if c.isalnum() else "_" for c in pair)
        for orientation in ("XY", "YX"):
            for row in read(results.suite / f"{stem}_{orientation}_{name}_Simultaneous.csv"):
                if row["governing"] != "V_mid_kN":
                    continue
                i = order[row["spandrel"], row["storey"]]
                shear = abs(float(row["V_mid_kN"]))
                if pair not in chosen[i] or shear > chosen[i][pair][0]:
                    chosen[i][pair] = shear, abs(mean(row) - seismic[i])
    if any(len(c) != len(pairs) for c in chosen):
        raise ValueError("Not every pair holds the lintel states")
    out["ETH"] = np.array([np.mean([v[1] for v in c.values()]) for c in chosen])
    return out


def write_wall_states(out, results, pairs):
    """Axial force and moments of the piers that act at the same instant, as the mean of the pairs.

    For every pier section four instants of each pair are kept: largest tension, largest compression, largest |M_X| and largest
    |M_Y|, from the orientation in which that quantity is larger. Gravity 1.0D + 0.3L is included; moments are magnitudes.
    """
    states = {"N_MAX": ("N_kN", ("MAX",), 1.0), "N_MIN": ("N_kN", ("MIN",), -1.0), "M_X": ("M_X_kNm", ("MAX", "MIN"), 0.0), "M_Y": ("M_Y_kNm", ("MAX", "MIN"), 0.0)}
    chosen = defaultdict(dict)
    for pair in pairs:
        stem = "ULS_" + "".join(c if c.isalnum() else "_" for c in pair)              # file names of the suite
        for orientation in ("XY", "YX"):
            for row in read(results.suite / f"{stem}_{orientation}_Wall_Pier_Actions_Simultaneous.csv"):
                if row["kind"] != "PIER":
                    continue
                for state, (channel, senses, sign) in states.items():
                    if row["governing"] != channel or row["sense"] not in senses:
                        continue
                    size = sign * float(row[channel]) if sign else abs(float(row[channel]))
                    key = row["set"], int(row["storey"]), row["cut"], state
                    if pair not in chosen[key] or size > chosen[key][pair][0]:
                        chosen[key][pair] = (size, float(row["N_kN"]), abs(float(row["M_X_kNm"])), abs(float(row["M_Y_kNm"])))
    rows = []
    for (pier, storey, cut, state), by_pair in sorted(chosen.items()):
        if len(by_pair) != len(pairs):
            raise ValueError(f"{pier} storey {storey}: not every pair holds the state {state}")
        mean = np.mean([v[1:] for v in by_pair.values()], axis=0)
        rows.append(dict(set=pier, storey=storey, cut=cut, state=state, N_kN=float(mean[0]), M_X_kNm=float(mean[1]), M_Y_kNm=float(mean[2])))
    write(out / "Wall_States.csv", rows)


def write_storeys(out, results, data):
    """Storey weights, storey shears, drifts, roof displacement and the modes of the response spectrum."""
    groups = sorted(data["diaphragms"], key=lambda g: float(g["master_xyz"][2]))
    levels = [float(g["master_xyz"][2]) for g in groups]
    manifest = json.loads((results.model / "OpenSees_Export_Manifest_V118.json").read_text(encoding="utf-8-sig"))
    weights = {int(r["story_number"]): r for r in read(results.model / manifest["esm_story_weight_csv"])}
    comparison = {(r["axis"], int(r["storey"])): r for r in read(results.suite / "ULS_Modal_LTHA_vs_MRSM_Storeys.csv")}
    spectrum = json.loads((results.mrsm / "MRSM_Results_V132.json").read_text(encoding="utf-8-sig"))
    design = {(axis, int(s["story_number"])): float(s["design_displacement_m"]) for axis in "XY" for s in spectrum[f"{axis}_E0"]["stories"]}
    values = ("ltha_shear_kN", "mrsm_shear_kN", "mrsm_shear_scaled_kN", "ltha_drift", "mrsm_design_drift")
    rows = []
    for i, group in enumerate(groups):
        storey = int(group["storey_number"])
        rows.append(dict(storey=storey, z_m=levels[i], height_m=levels[i] - (levels[i - 1] if i else float(data["base_z_m"])),
                         dead_kN=float(weights[storey]["dead_load_kN"]), live_kN=float(weights[storey]["other_live_load_kN"]),
                         **{f"{v}_{axis}": float(comparison[axis, storey][v]) for axis in "XY" for v in values},
                         **{f"mrsm_displacement_m_{axis}": design[axis, storey] for axis in "XY"}))
    write(out / "Storeys.csv", rows)
    write(out / "Modes.csv", [dict(mode=int(m["mode"]), period_s=float(m["period_s"]), UX_percent=float(m["UX_participation_percent"]), UY_percent=float(m["UY_participation_percent"]),
                                   RZ_percent=float(m["RZ_participation_percent"])) for m in spectrum["X_E0"]["modal_rows"]])
    write(out / "Spectrum_Scaling.csv", [dict(axis=axis, unscaled_kN=float(spectrum[f"{axis}_E0"]["unscaled_modal_base_shear_kN"]), esm_kN=float(spectrum[f"{axis}_E0"]["reference_ESM_base_shear_kN"]),
                                              scale=float(spectrum[f"{axis}_E0"]["force_scale"])) for axis in "XY"])


def write_gravity_path(out, results):
    """Vertical force that each element family passes to the joints of every floor at 1.0D + 1.0L."""
    totals = defaultdict(float)
    for r in read(one(results.gravity, f"*{GRAVITY}_Floor_Load_Path.csv")):
        totals[int(r["floor"]), r["joint"], r["source"]] += float(r["Fz_kN"])
    write(out / "Gravity_Path.csv", [dict(floor=f, joint=j, source=s, Fz_kN=v) for (f, j, s), v in sorted(totals.items())])
    write(out / "Gravity_Sources.csv", [{k: v for k, v in r.items() if k != "response_case"} for r in read(one(results.gravity, f"*{GRAVITY}_Load_Path_Summary.csv"))])


def write_slabs(out, results, data):
    """Largest slab moments, shears and deflections of every floor panel at 1.0D + 1.0L, over all storeys.

    The deflection is measured from the mean of the panel edges at mid-side (free edges and wall edges left out). Moments are
    the values at the element centres, so the values at the faces of the supports are larger.
    """
    nodes = {int(n): np.array(p, float) for n, p in data["nodes"].items()}
    with np.load(one(results.gravity, f"*{GRAVITY}_Response_State.npz")) as state:
        down = dict(zip(state["node_tags"].tolist(), (-1000.0 * state["displacement"][:, 2]).tolist()))
    at = {tuple(np.round(p, 3)): n for n, p in nodes.items()}
    panels = defaultdict(lambda: defaultdict(float))
    for r in read(one(results.gravity, f"*{GRAVITY}_Shell_Actions.csv")):
        if r["category"] != "SLAB":
            continue
        corner = (int(float(r["x_m"]) // 6) * 6, int(float(r["y_m"]) // 6) * 6)
        for c in ("Mxx_kNm_m", "Myy_kNm_m"):
            value = float(r[c])
            panels[corner][c + "_hogging"] = max(panels[corner][c + "_hogging"], -value)
            panels[corner][c + "_sagging"] = max(panels[corner][c + "_sagging"], value)
        panels[corner]["shear_kN_m"] = max(panels[corner]["shear_kN_m"], abs(float(r["Vxz_kN_m"])), abs(float(r["Vyz_kN_m"])))
    for (x, y), values in panels.items():
        for group in data["diaphragms"]:
            z = float(group["master_xyz"][2])
            find = lambda a, b: at.get(tuple(np.round((x + a, y + b, z), 3)))                               # noqa: E731
            core = y == 6 and x in (6, 12)
            free = 2.0 if x == 6 else 4.0                                                                     # edge of the lift shaft
            middle = find(free, 3) if core else find(3, 3)
            edges = [find(free, 0), find(free, 6)] if core else [find(3, 0), find(3, 6), find(0, 3), find(6, 3)]
            values["deflection_mm"] = max(values["deflection_mm"], down[middle] - float(np.mean([down[n] for n in edges if n])))
    write(out / "Slab_Panels.csv", [dict(x_m=x, y_m=y, panel="edge of the lift shaft" if y == 6 and x in (6, 12) else "6 m x 6 m", **values) for (x, y), values in sorted(panels.items())])


def suite_response(folder):
    """{quantity: value} of one time-history suite: mean over the pairs of the larger orientation; forces of members divided by R_mu."""
    cases = read(folder / "ULS_Modal_LTHA_Case_Summary.csv")
    events = sorted({r["event"] for r in cases})
    out = {}
    for name in RUN_VALUES:
        out[name] = float(np.mean([max(float(r[name]) for r in cases if r["event"] == e) for e in events]))
    largest = lambda table, channel, keep: max(float(r[f"{channel}_mean_abs"]) for r in read(folder / f"ULS_SUITE_{table}_Statistics.csv") if keep(r))     # noqa: E731
    out["lintel_shear_kN"] = largest("Coupling_Beam_Actions", "V_mid_kN", lambda r: True)
    for pier, channel in (("P1", "N_kN"), ("P1", "M_X_kNm"), ("P2", "M_X_kNm")):
        out[f"pier_{pier}_{channel}"] = largest("Wall_Pier_Actions", channel, lambda r: r["kind"] == "PIER" and r["set"] == pier)
    for family in ("CONVENTIONAL OUTRIGGER", "BELT TRUSS", "CAP TRUSS"):
        out[f"diagonals_{family.replace(' ', '_').lower()}_N_kN"] = largest("Brace_Damper_Demand", "N_kN", lambda r: r["family"] == family)
    return out


def write_damper_suites(out, braced, folders):
    """Damper demands per device and the building response of every suite beside the building with steel braces."""
    devices, response, runs, first_spring = {}, {"BRACED": suite_response(Path(braced))}, [], None
    for folder in map(Path, folders):
        meta = json.loads((folder / "ULS_Modal_LTHA_Suite.json").read_text(encoding="utf-8-sig"))
        dampers = int(meta.get("dampers") or 0)
        rows = read(folder / "ULS_Damper_Suite.csv") if dampers else []
        spring = float(rows[0]["K_kN_per_m"]) if rows else 0.0
        first_spring = first_spring or spring
        label = f"C{round(100 * meta['cd_factor']):03d}" if dampers else "BRACED"
        label += f"_K{round(spring / 1000)}" if dampers and abs(spring / first_spring - 1) > 1e-6 else ""
        label += "" if abs(meta["damping_ratio"] - 0.05) < 1e-9 else f"_D{round(1000 * meta['damping_ratio']):02d}"
        runs.append(dict(label=label, cd_factor=float(meta.get("cd_factor") or 1.0) if dampers else 0.0, damping_ratio=float(meta["damping_ratio"]), dampers=dampers, spring_kN_per_m=spring,
                         pairs=len(meta["pairs"]), model_sha256=meta["model_sha256"]))
        response[label] = suite_response(folder)
        for r in rows:
            row = devices.setdefault(r["object"], {k: r[k] for k in ("object", "group", "storey", "bay", "axis", "K_kN_per_m", "Cd_kN_s_per_m_pow_alpha", "alpha")})
            for c in ("force_kN", "piston_stroke_mm", "piston_velocity_m_per_s", "elongation_mm", "energy_kJ"):
                row.update({f"{c}_mean_{label}": float(r[f"{c}_mean"]), f"{c}_max_{label}": float(r[f"{c}_max"])})
    write(out / "Damper_Devices.csv", list(devices.values()))
    write(out / "Suite_Response.csv", [dict(quantity=q, **{label: response[label][q] for label in response}) for q in response["BRACED"]])
    write(out / "Damper_Runs.csv", runs)


def write_damper_modes(out, mrsm, devices):
    """Elongation of every damper position in the main mode of its direction and the energy of one cycle.

    The mode is scaled to its own spectral response without the ductility factor (C(T)/Omega_u, the target of the records).
    The energy of the damper with its spring comes from ``components.sections.devices.maxwell_harmonic_cycle``; the workbook
    computes the energy of the dashpot alone with a formula.
    """
    from components.sections.devices import maxwell_harmonic_cycle

    spectrum = json.loads((mrsm / "MRSM_Results_V132.json").read_text(encoding="utf-8-sig"))
    rows = []
    for axis in "XY":
        result = spectrum[f"{axis}_E0"]
        modes = result["modal_rows"]
        main_mode = max(range(len(modes)), key=lambda i: float(modes[i][f"U{axis}_participation_percent"]))
        mode = modes[main_mode]
        table = {r["object"]: i for i, r in enumerate(read(mrsm / f"ULS_{axis}_E0_Brace_Damper_Demand.csv"))}
        with np.load(mrsm / f"ULS_{axis}_E0_Modal_Component_Values.npz") as archive:
            elongation = np.abs(archive["brace"][main_mode, :, 1]) * R_MU
        for r in (r for r in devices if r["axis"] == axis):
            u = float(elongation[table[r["object"]]])
            cycle = maxwell_harmonic_cycle(amplitude_m=u, period_s=float(mode["period_s"]), K_kN_m=float(r["K_kN_per_m"]),
                                           Cd_kN_s_m_alpha=float(r["Cd_kN_s_per_m_pow_alpha"]), alpha=float(r["alpha"]))
            rows.append(dict(object=r["object"], group=r["group"], axis=axis, mode=int(mode["mode"]), period_s=float(mode["period_s"]),
                             mass_percent=float(mode[f"U{axis}_participation_percent"]), elongation_mm=1000 * u, cycle_energy_with_spring_kJ=float(cycle["cycle_heat_kNm"]),
                             cycle_force_with_spring_kN=float(cycle["peak_sampled_force_kN"])))
    write(out / "Damper_Modes.csv", rows)


if __name__ == "__main__":
    raise SystemExit(main())
