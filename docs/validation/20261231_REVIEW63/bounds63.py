"""[REF docs/source/docs/validation/20261231_REVIEW63/bounds63.py.md]
Apply the Review 62 joint envelope and restraint bounds to the two new T3 windows.

Run from the repository root with python -u -B -X utf8 bounds63.py INPUT NEW_OUTPUT.
INPUT holds either Review/M1 and Members/M1 (also M3), or use --flat for one
directory with both layouts' Checks63, Strains63, Window63 and Beam63 CSVs.
The static Review 62 tables and FINAL_SIZES map remain at their repository paths.
Source hashes normalize CRLF only. No model, historical simulation or live file
is opened. Only geometry and conditional cage assumptions carry over from 62.

See docs/validation/20261231_REVIEW62/joints62.py and restraint62.py for the
underlying assumptions and references. Each directed joint bound uses the
upper column end I transverse resultant envelope + 0.01 kN, in adverse sense.
No direct panel histories. No upper bound at the roof. The Vcol=0 comparison
does not cover reversed shear. Link continuity, confinement, through-plate
restraint and anchorage remain unproved. The side test and 415 MPa sensitivity
are distinct from the main 550 MPa comparison. The prior elastic summary is
outside this two-window update.

Use the as-run T3 beam limits selected by the static zone correspondence, even
where schedule legs changed. Native beam corner proxy, wall panel ratios and
sampled core compression have different coverage. The 0.006 marker is only a
plain concrete loss comparison. Bounds hold archived demands fixed and cannot
predict response to modified restraint. Wall end limits are reporting markers.
"""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import psutil

BASE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_62")
MAP = Path("docs/validation/20261230_FINAL_SIZES/Tables/Map.csv")
LAYOUTS = ("M1", "M3")
FY = 550.0
PINS = {
    "JointDirections62.csv": "2d82b0b9f5684696ac89e967bf626d00f5c14b86cf39205e64376cb1fe2c8f0c",
    "BeamRestraint62.csv": "1501a0a381fbd8e72265bec99c21b3bda6ca5eb7be3418f5bb0d3dca7b7af90f",
    "WallRestraint62.csv": "d42c117db94ce20c74d2f32e4ee0ec71dcb14a9fcb42e110b7f1422355c89c35",
    "Map.csv": "56e6179051b96e932bdd647b3810fc273b8ee83c9909ca3e4205024d36b1d4eb",
    "M1Checks63.csv": "d7a44c6242c809e94cf2150f96786b7720288dc8cfcfb44b9e42987291d4213b",
    "M1Strains63.csv": "181ead727584ed63df889caffdaca355ad5ecaeb64860799fab2f28e3ee59098",
    "M1Window63.csv": "2dbb9dafa7fb35af1d0f804f02028a0686147bc5420bed880e12c04acae54b85",
    "M1Beam63.csv": "bba14a65412ffd89b0492336b064ce8a1232cf1d7bbe194a8405e0588c5a6fb7",
    "M3Checks63.csv": "058858b611d78c45abf72d72c552ea1fa5e522bd376ccf845b5af992bb7774af",
    "M3Strains63.csv": "d6dc38a5ccc15837368f36b7be5946def84771078fdf7121b166cc180302b615",
    "M3Window63.csv": "6b531dd6af398990b27a30888f862cda6d17b7d6f94c714617cda2ba807b0af2",
    "M3Beam63.csv": "83e08855cb5df2de19e310fc624aa081e4940293b8f77543b1953cb04629e2f8",
}


def read(path):
    """[REF docs/source/docs/validation/20261231_REVIEW63/bounds63.py.md]"""
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != PINS[path.name]:
        raise ValueError(f"Unexpected source bytes for {path.name}")
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def sections():
    """[REF docs/source/docs/validation/20261231_REVIEW63/bounds63.py.md]"""
    groups = defaultdict(list)
    specs = read(BASE / "BeamRestraint62.csv")
    schedule = {r["schedule_section"]: r for r in specs}
    assert len(specs) == len(schedule) == 171
    pieces = Counter()
    zones = Counter()
    for r in read(MAP):
        if r["kind"] == "BEAM":
            section = r["matched_id"]
            groups[r["member"]].append(schedule[section])
            pieces[section] += len(json.loads(r["indices"]))
            zones[section] += 1
    assert (
        len(groups) == 750
        and sum(pieces.values()) == 3300
        and sum(zones.values()) == 1778
    )
    for section, detail in schedule.items():
        assert pieces[section] == int(detail["pieces"]) and zones[section] == int(
            detail["zones"]
        )
    wall = read(BASE / "WallRestraint62.csv")
    assert len(wall) == 6 and sum(int(r["ends"]) for r in wall) == 450
    return groups, wall


def layout_results(folder, flat, layout, groups, wall, directions):
    """[REF docs/source/docs/validation/20261231_REVIEW63/bounds63.py.md]"""

    def table(key):
        group = "Members" if key == "Beam" else "Review"
        prefix = folder if flat else folder / group / layout
        return read(prefix / f"{layout}{key}63.csv")

    (window,) = table("Window")
    assert window["job"] == f"OutriggerBeamsT3_{layout}_Gorkha_XY_ULS_1"
    assert (
        window["relaxed"] == "0"
        and int(window["states"]) == {"M1": 3124, "M3": 3122}[layout]
    )
    checks = table("Checks")
    forces = [r for r in checks if r["check"] == "column_shear"]
    columns = {r["member"]: r for r in forces}
    assert len(forces) == len(columns) == 450 and set(columns) == {
        r["column_below"] for r in directions
    }
    assert all(r["unit"] == "kN" and 0 < float(r["demand"]) < 10000 for r in forces)
    beams = {r["beam"]: r for r in table("Beam")}
    assert set(beams) == set(groups)
    beam_proxy = defaultdict(list)
    for r in checks:
        if r["check"] == "beam_core":
            beam_proxy[r["member"]].append(float(r["use"]))
    assert set(beam_proxy) == set(groups) and sum(map(len, beam_proxy.values())) == 3300
    for key, beam in beams.items():
        assert beam["job"] == window["job"] and len(beam_proxy[key]) == int(
            beam["segments"]
        )
        assert max(beam_proxy[key]) == float(beam["core_use"])
        assert all(
            float(r[k]) == float(beam[k])
            for r in groups[key]
            for k in ("width_mm", "depth_mm")
        )
    for row in directions:
        level = int(row["storey"])
        assert int(columns[row["column_below"]]["storey"]) == level
        above = row["column_above"]
        assert bool(above) == (level < 25)
        if above:
            assert int(columns[above]["storey"]) == level + 1
        assert all(int(beams[b]["storey"]) == level for b in row["beams"].split())
    samples = {r["region"]: r for r in table("Strains") if r["material"] == "confined"}
    wall_proxy = [float(r["use"]) for r in checks if r["check"] == "wall_core"]
    assert len(wall_proxy) == 3200
    result = []
    for kind, count in (("BEAM", 3300), ("WALL_END_ZONE", 1150)):
        beam = kind == "BEAM"
        sample = samples[kind]
        assert int(sample["pieces"]) == count and sample["layout"] == layout
        measured = float(sample["sampled_max_compression"])
        series = (
            [(b, r, max(beam_proxy[b])) for b in groups for r in groups[b]]
            if beam
            else [("", r, max(wall_proxy)) for r in wall]
        )
        assert all(0 <= v < 1 for b, r, v in series)
        # Roundoff cushions match restraint62. The sample maximum is not linked
        # to a specific section, so take the smallest compatible threshold.
        guarded = measured + 1e-8
        proxy = max((v + 1e-6) * float(r["T3_limit"]) for b, r, v in series)
        out = dict(
            layout=layout,
            region=kind,
            native_source="Corner bar" if beam else "Web and end panels",
            T3_native_ratio=max(v for b, r, v in series),
            native_strain_upper=proxy,
            sampled_compression=measured,
            native_over_plain_peak_upper=proxy / 0.002,
            sampled_over_plain_peak=guarded / 0.002,
            native_over_plain_loss_upper=proxy / 0.006,
            sampled_over_plain_loss_upper=guarded / 0.006,
        )
        for field in ("outer_only_peak", "outer_only_limit", "conditional_limit_floor"):
            use, member = max(
                ((v + 1e-6) * float(r["T3_limit"]) / float(r[field]), b)
                for b, r, v in series
            )
            out[f"native_over_{field}_upper"] = use
            out[f"sample_over_{field}_upper"] = guarded / min(
                float(r[field]) for b, r, v in series
            )
            if field == "conditional_limit_floor":
                out["beam_setting_native_bound"] = member
        result.append(out)
    return {k: float(r["demand"]) + 0.01 for k, r in columns.items()}, result


SCENARIOS = {
    "base": ("bar_term_kN", "Vjc_base_kN", FY, "link_use"),
    "faces": ("bar_term_kN", "Vjc_faces_kN", FY, "face_link_use"),
    "side": ("side_test_kN", "Vjc_base_kN", FY, "side_link_use"),
    "side_faces": ("side_test_kN", "Vjc_faces_kN", FY, "side_face_link_use"),
    "side_415": ("side_test_kN", "Vjc_base_kN", 415.0, "side_415_use"),
}


def ratio(r, scenario, layout):
    """[REF docs/source/docs/validation/20261231_REVIEW63/bounds63.py.md]"""
    term, concrete, fy, _ = SCENARIOS[scenario]
    extra = float(r[term]) + r[layout + "_I_bound_kN"] - float(r[concrete])
    return max(extra, 0.0) * 1000 / (fy * float(r["assumed_Ajh_mm2"]))


def joint_tables(source, shears):
    # Keep static geometry and cage assumptions, discard every prior force.
    """[REF docs/source/docs/validation/20261231_REVIEW63/bounds63.py.md]"""
    keys = list(source[0])
    static = keys[: keys.index("roof_moment_waiver") + 1]
    dynamic = keys[keys.index("max_envelope_case") :]
    assert len(source) == len({(r["column_below"], r["axis"]) for r in source}) == 900
    directions = []
    for raw in source:
        r = {k: raw[k] for k in static}
        upper = r["column_above"]
        for m in LAYOUTS:
            r[m + "_I_bound_kN"] = shears[m][upper] if upper else ""
        r.update(dict.fromkeys(dynamic, ""))
        if upper:
            worst = max(LAYOUTS, key=lambda m: shears[m][upper])
            envelope = float(r["bar_term_kN"]) + shears[worst][upper]
            area = max(envelope - float(r["Vjc_base_kN"]), 0.0) * 1000 / FY
            r.update(max_envelope_case=worst, bound_kN=envelope, Ajh_need_mm2=area)
            for key, (_, _, _, field) in SCENARIOS.items():
                r[field] = ratio(r, key, worst)
                assert r[field] == max(ratio(r, key, m) for m in LAYOUTS)
            r["side_fy_needed_MPa"] = r["side_link_use"] * FY
            assert abs(area / float(r["assumed_Ajh_mm2"]) - r["link_use"]) < 1e-10
        directions.append(r)
    summary = []
    for layout in LAYOUTS:
        for axis in "XY":
            group = [r for r in directions if r["axis"] == axis]
            eligible = [r for r in group if r["column_above"]]
            assert len(group) == 450 and len(eligible) == 432
            row = dict(
                layout=layout,
                event_XY="Gorkha",
                direction=axis,
                T3_elastic_combined_max_both_axes="",
                directions=len(group),
                roof=len(group) - len(eligible),
                upper_end_bounds=len(eligible),
                direct_joint_histories=0,
                source_review=63,
                Vcol_zero_max_link_use=max(
                    float(r["Vcol_zero_link_use"]) for r in group
                ),
            )
            for key in SCENARIOS:
                worst = max(eligible, key=lambda r: ratio(r, key, layout))
                value = ratio(worst, key, layout)
                row[key + "_max_link_use"] = value
                row[key + "_above_1"] = sum(ratio(r, key, layout) > 1 for r in eligible)
                row[key + "_column_below"] = worst["column_below"] if value else ""
            summary.append(row)
    return directions, summary


def main():
    """[REF docs/source/docs/validation/20261231_REVIEW63/bounds63.py.md]"""
    if not __debug__:
        raise RuntimeError("Assertions required")
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if os.name == "nt" else 19)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--flat", action="store_true")
    args = cli.parse_args()
    groups, walls = sections()
    source = read(BASE / "JointDirections62.csv")
    shears, bounds = {}, []
    for layout in LAYOUTS:
        shears[layout], restraint = layout_results(
            args.input, args.flat, layout, groups, walls, source
        )
        bounds.extend(restraint)
    directions, summary = joint_tables(source, shears)
    args.output.mkdir(parents=True, exist_ok=True)
    tables = {
        "JointDirections63.csv": directions,
        "JointSummary63.csv": summary,
        "RestraintBounds63.csv": bounds,
    }
    if any((args.output / name).exists() for name in tables):
        raise FileExistsError("Use a fresh output location")
    for name, table in tables.items():
        digits = 12 if "Restraint" in name else 8
        with (args.output / name).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=table[0], lineterminator="\n")
            writer.writeheader()
            for row in table:
                writer.writerow(
                    {
                        k: round(v, digits) if isinstance(v, float) else v
                        for k, v in row.items()
                    }
                )
        print(name, len(table))


if __name__ == "__main__":
    main()
