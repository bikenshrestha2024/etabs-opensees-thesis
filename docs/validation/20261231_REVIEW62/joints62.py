"""Audit the five published Trial 3 windows. No model, analysis or live files.
[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]

From repository root run python -B joints62.py NEW_DIRECTORY. Requires Python 3.10+.
All 22 UTF-8 CSVs are read once and pinned by filename and LF-normalized SHA-256.
The old Review 56 table supplies only axis labels and connectivity. Every column
interface and every incident beam end must coincide with the final T3 map.
Review 61 reconciles the four-leg T3 receivers with their six-leg successor.
The beam longitudinal areas, widths and column ties used here are unchanged.

NBC 105:2025 Annex A, pp.68-72, 74, sections 4.3, 4.4.1 and 4.4.4. PDF p.93:
https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=93
For Aej use the narrower framing beam and full square column depth. The base
comparison takes no beam-confinement enhancement. A face-count alternative
shows potential uplift only. One-sided directions use exterior demand. Retain
the larger load sense, including reversal on a single beam. Envelope the main
bar grouping of common_bars._levels and check_trials.installed_ends. Separately
stress-test each end with its heavier half, including side bars and centre bars.
That last sensitivity is neither a prescribed area nor a simultaneous force.

The archived column_shear value is hypot(max|Vy,I|,max|Vz,I|), an upper bound
for any transverse component at end I of that column. See full_recorders.py
(precision 7), member_states.states and .tables (6 significant digits), and
record_demands.py. For inputs under 10,000 kN add 0.01 kN for rounding.
For each direction below the roof use ONLY end I of the column above.
If |Vcol| <= B, |1.25 fy Ast - Vcol| <= 1.25 fy Ast + B. This is an adverse
bound on the NBC expression for that end, not a recovered joint history.
There is no upper column at the roof. The all-storey Vcol=0 comparison is
conditional on taking no positive deduction. It cannot bound reversed shear.
No signed panel distortion, out-of-plane transfer, axial interaction or cyclic
anchorage check follows from these tables. No column peak is paired with a
beam peak. The strong-column roof waiver applies only to the moment ratio.

Installed link areas assume the weaker of the two adjacent cages continued
through the shallowest framing beam with full effectiveness. Check the
confinement minimum separately at the limiting cell h=300 mm. This does not
prove continuity, actual cell size, bend layout or bar restraint. Fe550 governs
the project comparisons. The Review 56 415 MPa credit is a sensitivity only.
"""

import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
TABLES = Path("docs/validation/20261230_FINAL_SIZES/Tables")
WINDOWS = {"M0": 60, "M2": 59, "M4": 58, "M5": 59, "M6": 59}
HASH = "fcefa0ff55a9a945124084e242620597416f8b162fb056a1964ef8f07d098bbb"
FCK, FY, C = 45.0, 550.0, 1300.0
PAD = 0.01


def check(condition, message):
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    if not condition:
        raise ValueError(message)


def evidence():
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    paths = [TABLES / "Map.csv", TABLES / "Sections.csv"]
    paths += [
        BASE / name
        for name in (
            "REVIEW_56/FrameJoints56.csv",
            "REVIEW_57/T3_Inputs57.csv",
            "REVIEW_57/T3_Elastic57.csv",
            "REVIEW_61/Snapshot61.csv",
            "REVIEW_61/BeamChanges61.csv",
        )
    ]
    paths += [
        BASE / f"REVIEW_{n}/{m}{label}{n}.csv"
        for m, n in WINDOWS.items()
        for label in ("Window", "Beam", "Checks")
    ]
    blobs = {p.name: p.read_bytes().replace(b"\r\n", b"\n") for p in paths}
    keys = sorted(
        k + "=" + hashlib.sha256(v).hexdigest() + "\n" for k, v in blobs.items()
    )
    check(
        len(keys) == 22 and hashlib.sha256("".join(keys).encode()).hexdigest() == HASH,
        "Published evidence changed. Verify the files before drawing conclusions.",
    )
    return {
        k[:-4]: list(csv.DictReader(io.StringIO(v.decode("utf-8-sig"))))
        for k, v in blobs.items()
    }


def unique(rows, key):
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    out = {r[key]: r for r in rows}
    check(len(out) == len(rows), f"Repeated {key}")
    return out


def schedules(src):
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    sections = unique(src["Sections"], "id")
    maps = src["Map"]
    by_key = {
        (s["kind"], s["member"], s["zone"]): sections[s["matched_id"]] for s in maps
    }
    check(len(by_key) == len(maps) == 2228, "Assignment count")
    changes = src["BeamChanges61"]
    check(len(changes) == 84 and len({x["beam"] for x in changes}) == 28, "S13 changes")
    for x in changes:
        check(
            by_key["BEAM", x["beam"], x["zone"]]["id"] == x["schedule_section"]
            and (x["storey"], x["T3_legs"], x["schedule_legs"]) == ("13", "4", "6"),
            "Unexpected beam revision",
        )
    below, above, ends, cols = {}, {}, defaultdict(dict), {}
    for r in maps:
        kind, member, zone = r["kind"], r["member"], r["zone"]
        s = by_key[kind, member, zone]
        check(
            s["kind"] == kind
            and float(s["fck_MPa"]) == FCK
            and float(s["fy_MPa"]) == FY,
            "Wrong material or member",
        )
        nodes = json.loads(r["ordered_nodes"])
        if kind == "COLUMN":
            ((i, j),) = nodes
            check(str(i) not in above and str(j) not in below, "Column order")
            above[str(i)] = below[str(j)] = member
            cols[member] = s
        elif zone in ("START", "END"):
            node = str(nodes[0][0] if zone == "START" else nodes[-1][-1])
            check(member not in ends[node], "Repeated beam end")
            ends[node][member] = s
    check(
        len(cols) == 450 and sum(len(ends[j]) for j in below) == 1250,
        "Column connections",
    )
    return below, above, ends, cols


def cases(src, below, above, ends):
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    snap = unique(src["Snapshot61"], "layout")
    inputs = unique(src["T3_Inputs57"], "layout")
    elastic = unique(
        [x for x in src["T3_Elastic57"] if x["family"] == "joints"], "layout"
    )
    check(
        set(snap) == set(inputs) == set(elastic) == {f"M{k}" for k in range(7)},
        "Layouts",
    )
    for m, s in snap.items():
        check(
            all(
                s[k] == inputs[m][k]
                for k in ("model_sha256", "bars_sha256", "event", "axis")
            )
            and s["axis"] == "XY"
            and inputs[m]["part"] == "1"
            and elastic[m]["checked_rows"] == "900"
            and elastic[m]["id"] in below
            and bool(s["finished_sha256"]) == (m in WINDOWS),
            "Snapshot " + m,
        )
    shears = {}
    for m, n in WINDOWS.items():
        (w,) = src[f"{m}Window{n}"]
        check(
            w["job"] == inputs[m]["job"]
            and w["model"] == snap[m]["model_sha256"]
            and w["finished_sha256"] == snap[m]["finished_sha256"]
            and w["states"] == snap[m]["states"]
            and w["relaxed"] == "0",
            "Identity " + m,
        )
        beams = unique(src[f"{m}Beam{n}"], "beam")
        forces = unique(
            [x for x in src[f"{m}Checks{n}"] if x["check"] == "column_shear"], "member"
        )
        check(len(beams) == 750 and set(forces) == set(below.values()), "Coverage " + m)
        for node, col in below.items():
            storey = int(forces[col]["storey"])
            if node in above:
                check(int(forces[above[node]]["storey"]) == storey + 1, "Column stack")
            for b, cage in ends[node].items():
                check(
                    int(beams[b]["storey"]) == storey
                    and beams[b]["job"] == w["job"]
                    and all(
                        float(beams[b][k]) == float(cage[k])
                        for k in ("width_mm", "depth_mm")
                    ),
                    "Beam map mismatch " + b,
                )
        check(
            all(
                0 < float(v["demand"]) < 10000 and v["unit"] == "kN"
                for v in forces.values()
            ),
            "Column units or precision",
        )
        shears[m] = {k: float(v["demand"]) + PAD for k, v in forces.items()}
    return snap, elastic, shears


def confine(s):
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    check(
        float(s["width_mm"]) == float(s["depth_mm"]) == C
        and s["legs_y"] == s["legs_z"],
        "Column geometry",
    )
    d, pitch, cover = (float(s[k]) for k in ("link_mm", "pitch_mm", "cover_mm"))
    bar = math.pi * d**2 / 4
    core = (C - 2 * cover) ** 2
    minimum = min(
        math.sqrt(4 * a / math.pi)
        for _, _, a in json.loads(s["fibres_y_z_mm_area_mm2"])
    )
    limit = min(C / 4, 8 * minimum, 100.0)
    # 4.3.3 is per bar, while 4.4.1.3 is across the joint. Keep both tests.
    need = max(0.18 * (C * C / core - 1), 0.05) * pitch * 300 * FCK / FY
    return dict(
        bars=int(s["bars"]),
        diameter_mm=d,
        pitch_mm=pitch,
        pitch_limit_mm=limit,
        legs=int(s["legs_y"]),
        area_per_leg_mm2=bar,
        assumed_cell_mm=300,
        Ash_min_550_mm2=need,
        Ash_use_550=need / bar,
        Ash_use_415_sensitivity=need * FY / 415 / bar,
        conditional_area_per_row_mm2=bar * int(s["legs_y"]),
    )


def areas(s):
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    bars = json.loads(s["fibres_y_z_mm_area_mm2"])
    levels = Counter(round(z, 6) for _, z, _ in bars)
    side = {
        z for z, n in levels.items() if n == 2 and z not in (min(levels), max(levels))
    }
    # Primary uses the larger of the two existing grouping conventions per face.
    main = [
        sum(a for _, z, a in bars if sign * z > 0 and round(z, 6) not in side)
        for sign in (1, -1)
    ]
    cutoff = [
        sum(a for _, z, a in bars if sign * z > 0.3 * float(s["depth_mm"]))
        for sign in (1, -1)
    ]
    half = max(sum(a for _, z, a in bars if sign * z >= 0) for sign in (1, -1))
    return [max(x, y) for x, y in zip(main, cutoff)], half


def directions(src, below, above, ends, cols, shears):
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    assigned, out = defaultdict(set), []
    for j in src["FrameJoints56"]:
        # No demand, strength, grade, dimension or link from this earlier study.
        node, st, axis = j["node"], int(j["storey"]), j["axis"]
        lower, upper, group = below[node], above.get(node), j["beams"].split()
        stack = [lower, upper] if upper else [lower]
        check(
            stack == j["columns"].split()
            and (st == 25) == (upper is None)
            and len(group) in (1, 2)
            and len(set(group)) == len(group)
            and assigned[node].isdisjoint(group),
            "Joint identity",
        )
        assigned[node].update(group)
        sides = [ends[node][beam] for beam in group]
        depth = min(float(s["depth_mm"]) for s in ends[node].values())
        width = min(C, *(float(s["width_mm"]) for s in sides))
        faces = len(ends[node])
        gain = {2: 1.0, 3: 1.2, 4: 1.5}[faces]
        concrete = C * width * math.sqrt(FCK) / 1000
        cages = [confine(cols[x]) for x in stack]
        available = min(
            math.floor(depth / x["pitch_mm"]) * x["conditional_area_per_row_mm2"]
            for x in cages
        )
        steel = [areas(s) for s in sides]
        direct, reverse = [
            sum(a[(k + sense) % 2] for k, (a, _) in enumerate(steel))
            for sense in (0, 1)
        ]
        force = 1.25 * FY * max(direct, reverse) / 1000
        half = 1.25 * FY * sum(h for _, h in steel) / 1000
        check(half >= force - 1e-6, "Face areas")
        row = dict(
            storey=st,
            column_below=lower,
            column_above=upper or "",
            axis=axis,
            beams=" ".join(group),
            sides=len(group),
            faces=faces,
            face_factor=gain,
            bj_min_mm=width,
            wj_mm=C,
            Aej_mm2=width * C,
            Vjc_base_kN=concrete,
            Vjc_faces_kN=gain * concrete,
            bar_A_mm2=direct,
            bar_B_mm2=reverse,
            bar_term_kN=force,
            side_test_kN=half,
            shallowest_mm=depth,
            assumed_Ajh_mm2=available,
            Vcol_zero_link_use=max(force - concrete, 0) * 1000 / (FY * available),
            max_Ash_use=max(x["Ash_use_550"] for x in cages),
            roof_moment_waiver=int(not upper),
        )
        for m, envelope in shears.items():
            row[m + "_I_bound_kN"] = envelope[upper] if upper else ""
        worst = max(shears, key=lambda m: shears[m][upper]) if upper else ""
        row["max_envelope_case"] = worst
        for k in (
            "bound_kN",
            "Ajh_need_mm2",
            "link_use",
            "face_link_use",
            "side_link_use",
            "side_face_link_use",
            "side_415_use",
            "side_fy_needed_MPa",
        ):
            row[k] = ""
        if upper:
            b = shears[worst][upper]
            need = max(force + b - concrete, 0) * 1000 / FY
            side_stress = max(half + b - concrete, 0) * 1000 / available
            row.update(
                bound_kN=force + b,
                Ajh_need_mm2=need,
                link_use=need / available,
                face_link_use=max(force + b - gain * concrete, 0)
                * 1000
                / (FY * available),
                side_link_use=side_stress / FY,
                side_face_link_use=max(half + b - gain * concrete, 0)
                * 1000
                / (FY * available),
                side_415_use=side_stress / 415,
                side_fy_needed_MPa=side_stress,
            )
        out.append(row)
    check(
        len(out) == len({(r["column_below"], r["axis"]) for r in out}) == 900
        and all(assigned[n] == set(ends[n]) for n in below)
        and Counter(r["axis"] for r in out) == {"X": 450, "Y": 450}
        and sum(r["roof_moment_waiver"] for r in out) == 36,
        "Direction coverage",
    )
    return sorted(out, key=lambda r: (r["storey"], int(r["column_below"]), r["axis"]))


def summary(dirs, snap, elastic):
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    out = []
    for m in sorted(snap):
        for axis in ("X", "Y"):
            direction = [r for r in dirs if r["axis"] == axis]
            subset = [r for r in direction if r["column_above"]] if m in WINDOWS else []
            entry = dict(
                layout=m,
                event_XY=snap[m]["event"],
                direction=axis,
                T3_elastic_combined_max_both_axes=float(elastic[m]["highest"]),
                directions=len(direction),
                roof=18,
                upper_end_bounds=len(subset),
                direct_joint_histories=0,
                source_review=WINDOWS.get(m, ""),
                Vcol_zero_max_link_use=max(x["Vcol_zero_link_use"] for x in direction),
            )
            for key, term, face, fy in (
                ("base", "bar_term_kN", False, FY),
                ("faces", "bar_term_kN", True, FY),
                ("side", "side_test_kN", False, FY),
                ("side_faces", "side_test_kN", True, FY),
                ("side_415", "side_test_kN", False, 415),
            ):

                def use(r):
                    resistance = r["Vjc_faces_kN" if face else "Vjc_base_kN"]
                    return (
                        max(r[term] + r[m + "_I_bound_kN"] - resistance, 0)
                        * 1000
                        / (fy * r["assumed_Ajh_mm2"])
                    )

                govern = max(subset, key=use) if subset else None
                entry[key + "_max_link_use"] = use(govern) if govern else ""
                entry[key + "_above_1"] = (
                    sum(use(r) > 1 for r in subset) if subset else ""
                )
                entry[key + "_column_below"] = (
                    govern["column_below"] if govern and use(govern) else ""
                )
            out.append(entry)
    return out


def main():
    """[REF docs/source/docs/validation/20261231_REVIEW62/joints62.py.md]"""
    parser = argparse.ArgumentParser(
        description="Reproduce the T3 joint audit from published CSVs."
    )
    parser.add_argument("destination", type=Path)
    folder = parser.parse_args().destination
    src = evidence()
    below, above, ends, cols = schedules(src)
    snap, elastic, shears = cases(src, below, above, ends)
    dirs = directions(src, below, above, ends, cols, shears)
    totals = summary(dirs, snap, elastic)
    counts = Counter(s["id"] for s in cols.values())
    cages = [
        dict(columns=counts[s["id"]], **confine(s))
        for s in src["Sections"]
        if s["id"] in counts
    ]
    check(len(cages) == 4 and sum(r["columns"] for r in cages) == 450, "Cages")
    folder.mkdir(parents=True, exist_ok=False)
    for name, values in (
        ("JointDirections62", dirs),
        ("JointSummary62", totals),
        ("JointCages62", cages),
    ):
        path = folder / (name + ".csv")
        with path.open("x", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(values[0]), lineterminator="\n")
            w.writeheader()
            for r in values:
                w.writerow(
                    {
                        k: round(v, 8) if isinstance(v, float) else v
                        for k, v in r.items()
                    }
                )
        print(path.name, len(values), hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
