"""[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]
Offline audit of published Trial 3 restraint assumptions and fixed-strain comparisons.

Run from the repository root with python -B restraint62.py NEW_DIRECTORY.
No raw histories, model imports, calibration or structural analysis.

The as-run four-leg S13 cases retain the recorded core limits. The six-leg
schedule and Review 61 bar sketches have no recorded response. A paired leg
requires the same outward tangent on both outer rows, mirrored across local
y=0. Other hoop arrangements are possible. Exact tangency neither verifies
ties, bends and anchorage nor constitutes a code requirement. Wall positions
are inferred from a hypothetical two-curtain arrangement, never measured.

References: Review 60 MethodsConfinement60.md and confinement60.py:predicted,
Review 61 grades61.py and beam61.py. Mander et al. (1988) Eqs. 5, 22–24, 29,
doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). The project applies the smaller
directional pressure and a separate hoop-fracture strain estimate. The wall
threshold is a report marker, not an argument of ConcreteCM.

No reported demand is recomputed. A beam's native core_use is the maximum
corner-bar strain proxy divided by its own segment limit, then enveloped over
segments (member_states.py and members58–60.py). Multiply the published maximum
by the largest compatible per-zone limit ratio on that beam for an upper bound.
For native wall data, bound both plain web and end panels from their shared
maximum ratio. Review 60 sample maxima are a separate series. The 0.006 plain
comparison is the project's cover-loss marker only. None of these bounds
predicts redistribution, damage, actual tie engagement or full-record behavior.
"""

import csv
from collections import Counter, defaultdict
import hashlib
import io
import json
import math
from pathlib import Path
import sys

BASE = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
TABLE = Path("docs/validation/20261230_FINAL_SIZES/Tables")
DIGESTS = {
    58: "3fdbfa96135bc6dfedd20ff160d28ee15df31a949b9dff1be354a07572c5e44b",
    59: "350dbc01831e2c0e8fc5fb3573d0ccdf8acc13dae907933a20d3db7d2374fc57",
    60: "d80bdcfadd1b3a9813d2f0fe8b75eb254bfe40444a30bd9eb6a24f233be94546",
    61: "c6ace5272e2a68efd973b163f9427f01501cabe0dfd746f3b7abfa13209fdc52",
    "Sections.csv": "840dbe733dbd3a149059fba40ab19fc0684bd2f9eb4e79330cbac615184565fb",
    "Map.csv": "56e6179051b96e932bdd647b3810fc273b8ee83c9909ca3e4205024d36b1d4eb",
    "WallAndHeader.json": "de2161854a32a4e15ecae0a62a33da68d6d22568c90780d00b73ac137ba8f157",
}
CASES = {"M0": 60, "M2": 59, "M4": 58, "M5": 59, "M6": 59}
FY, PLAIN = 550.0, 36.0  # MPa from frozen schedules and Review 60 material cards


def checked(path, digest):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Evidence differs at {path}")
    return data


def rows(data):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def table(name, rev=None):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    if rev is None:
        return rows(checked(TABLE / name, DIGESTS[name]))
    index = Path(f"docs/validation/20261231_REVIEW{rev}/Evidence.csv")
    path = BASE / f"REVIEW_{rev}/{name}{rev}.csv"
    (entry,) = [
        r for r in rows(checked(index, DIGESTS[rev])) if r["path"] == path.as_posix()
    ]
    return rows(checked(path, entry["sha256"]))


def strength(pressure):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    r = pressure / PLAIN
    assert 0 <= r < 1  # increasing branch of the pressure relation
    return PLAIN * (-1.254 + 2.254 * math.sqrt(1 + 7.94 * r) - 2 * r)


def section(w, d, c, h, s, db, nw, nd, area):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md] Project model, two-leg proxy, and conditional strain floor.

    With at least a working outer hoop in each direction, deposited hoop
    ratio S >= S2. For the unchanged gross core geometry, arching <= 1
    and the larger of actual/proxy longitudinal area bounds ke. Even if
    every listed transverse leg is effective, pressure <= pmax. Therefore
    eps_cu >= .004 + .6*.06*fy*S2/fcc(pmax). This bounds the marker only.
    Exact active positions are unknown. The outer scenario repeats the
    installed rectangular model with only four corner positions credited.
    """
    b, e = w - 2 * c - h, d - 2 * c - h
    a = math.pi * h * h / 4 / s
    spacing = (1 - (s - h) / (2 * b)) * (1 - (s - h) / (2 * e))

    def section_ratio(i, j):
        return (2 * (i + j) - 4) * math.pi * db**2 / (4 * b * e)

    def response(i, j):
        x = (b - h - db) / (i - 1) - db
        y = (e - h - db) / (j - 1) - db
        arch = 1 - ((i - 1) * x * x + (j - 1) * y * y) / (3 * b * e)
        ke = arch * spacing / (1 - section_ratio(i, j))
        assert min(x, y, ke) > 0
        fc = strength(ke * FY * a * min(i / b, j / e))
        peak = 0.002 * (1 + 5 * (fc / PLAIN - 1))
        cutoff = 0.004 + 0.6 * 0.06 * FY * a * (i / b + j / e) / fc
        assert cutoff > peak
        return fc, peak, cutoff

    fc, p, u = response(nw, nd)
    f2, p2, u2 = response(2, 2)
    ke_max = spacing / (1 - max(area / (b * e), section_ratio(nw, nd)))
    upper_fc = strength(ke_max * FY * a * min(nw / b, nd / e))
    floor = 0.004 + 0.6 * 0.06 * FY * a * (2 / b + 2 / e) / upper_fc
    assert 0 < floor <= min(u, u2) and max(fc, f2) <= upper_fc
    return dict(
        T3_fcc_MPa=fc,
        T3_peak=p,
        T3_limit=u,
        outer_only_fcc_MPa=f2,
        outer_only_peak=p2,
        outer_only_limit=u2,
        conditional_limit_floor=floor,
    )


def verify_law(law, r):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    for key, ref in zip(
        ("T3_fcc_MPa", "T3_peak", "T3_limit"), ("fcc_MPa", "eps_cc", "eps_cu")
    ):
        assert math.isclose(law[key], float(r[ref]), rel_tol=1e-10)


def geometry(bars, h):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md] Number of bars on outer faces and available paired straight tangents."""
    levels = [max(bars, key=lambda p: s * p[1])[1] for s in (1, -1)]
    faces = [[p for p in bars if p[1] == level] for level in levels]
    edges = [
        {round(s * y + r, 5) for y, z, r in face if s * y > 0}
        for face in faces
        for s in (1, -1)
    ]
    common = set.intersection(*edges)
    valid = [
        x
        for x in common
        if all(
            abs(y - s * (x + h / 2)) >= r + h / 2 - 1e-5
            for s in (1, -1)
            for y, z, r in bars
        )
    ]
    assert all(max(group) == max(valid) for group in edges)
    side = Counter(z for y, z, r in bars if min(abs(z - l) for l in levels) > 75)
    assert all(count == 2 for count in side.values())
    return len(faces[0]), len(faces[1]), 2 * len(valid), 2 + len(side)


def beams():
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    edits = {(r["beam"], r["zone"]): r for r in table("BeamChanges", 61)}
    sketches = {(r["beam"], r["zone"]): r for r in table("BeamSupports", 61)}
    sections = {r["id"]: r for r in table("Sections.csv") if r["kind"] == "BEAM"}
    keys = "width_mm depth_mm cover_mm hoop_mm pitch_mm restrained_bar_mm legs_y legs_z".split()
    original = defaultdict(list)
    for r in table("FrameCores", 60):
        if r["family"] == "BEAM":
            original[tuple(float(r[k]) for k in keys)].append(r)
    groups = defaultdict(list)
    for z in table("Map.csv"):
        if z["kind"] == "BEAM":
            groups[z["matched_id"]].append(z)
    details, by_beam = [], defaultdict(list)
    totals = Counter()
    for key, zones in sorted(groups.items()):
        r = sections[key]
        w, d, c, h, s, db = (
            float(r[k])
            for k in (
                "width_mm",
                "depth_mm",
                "cover_mm",
                "link_mm",
                "pitch_mm",
                "tie_bar_mm",
            )
        )
        current, nd = int(r["legs_y"]), int(r["legs_z"])
        refs = [(z["member"], z["zone"]) for z in zones]
        (old,) = set(edits.get(k, {}).get("T3_section", key) for k in refs)
        nw = 4 if old != key else current
        if old != key:
            assert current == 6 and all(
                edits[k]["T3_legs"] == "4" and edits[k]["schedule_section"] == key
                for k in refs
            )
        pieces = sum(len(json.loads(z["indices"])) for z in zones)
        params = (w, d, c, h, s, db, nw, nd)
        totals[params] += pieces
        bars = [
            (y, z, math.sqrt(a / math.pi))
            for y, z, a in json.loads(r["fibres_y_z_mm_area_mm2"])
        ]
        area = sum(math.pi * a**2 for y, z, a in bars)
        assert math.isclose(area, float(r["As_mm2"]), abs_tol=1e-5)
        law = section(*params, area)
        for entry in original[params]:
            verify_law(law, entry)
        top, bot, pairs, sides = geometry(bars, h)
        assert sides >= nd
        short = min(top, bot) < current
        assert all((k in sketches) == short for k in refs)

        def label(legs):
            if min(top, bot) < legs:
                return "Face count short"
            return "No exact alignment" if pairs < legs else "Tangent lines available"

        note = "Unverified"
        if short:
            sk = sketches[refs[0]]
            assert sk["matched_id"] == key
            for face in ("top", "bottom"):
                for pos in sk[f"sketch_only_{face}_D16_y_mm"].split():
                    bars.append(
                        (float(pos), float(sk[f"sketch_only_{face}_D16_z_mm"]), 8)
                    )
            if sk["relocation_required"] == "YES":
                bars = [
                    (
                        math.copysign(52.3, y) if z == -421.5 and abs(y) == 90.5 else y,
                        z,
                        a,
                    )
                    for y, z, a in bars
                ]

            # Review 61 coordinates have 0.001 mm precision. Compare tangent edges
            # rounded to the same precision without changing the frozen bars.
            def outer(sign):
                level = max(sign * z + a for y, z, a in bars)
                return {
                    round(abs(y) + a, 3)
                    for y, z, a in bars
                    if abs(sign * z + a - level) < 1e-6 and y > 0
                }

            assert len(outer(1) & outer(-1)) * 2 >= current
            note = (
                "Sketch only with relocation"
                if sk["relocation_required"] == "YES"
                else "Sketch only"
            )
        row = dict(
            T3_section=old,
            schedule_section=key,
            zones=len(zones),
            pieces=pieces,
            width_mm=w,
            depth_mm=d,
            hoop_mm=h,
            pitch_mm=s,
            T3_legs_y=nw,
            schedule_legs_y=current,
            legs_z=nd,
            top_outer=top,
            bottom_outer=bot,
            paired_vertical=pairs,
            opposing_side_rows_including_corners=sides,
            T3_proxy_positions=2 * (nw + nd) - 4,
            longitudinal_bars=len(json.loads(r["fibres_y_z_mm_area_mm2"])),
            T3_geometry=label(nw),
            schedule_geometry=label(current),
            placement=note,
            **law,
        )
        details.append(row)
        for z in zones:
            by_beam[z["member"]].append(row)
    assert totals == Counter(
        {k: sum(int(r["elements"]) for r in records) for k, records in original.items()}
    )
    assert (
        len(by_beam) == 750
        and len(details) == 171
        and len({r["T3_section"] for r in details}) == 168
    )
    assert sum(totals.values()) == 3300 and sum(len(g) for g in groups.values()) == 1778
    assert (
        sum(
            r["pieces"]
            for r in details
            if r["T3_proxy_positions"] > r["longitudinal_bars"]
        )
        == 1366
    )
    assert (
        sum(r["zones"] for r in details if r["T3_legs_y"] != r["schedule_legs_y"]) == 84
    )
    for key in ("T3_geometry", "schedule_geometry"):
        print(
            key,
            Counter(r[key] for group in by_beam.values() for r in group),
            "distinct flagged beams",
            sum(
                any(r[key] != "Tangent lines available" for r in group)
                for group in by_beam.values()
            ),
        )
    return details, by_beam


def walls():
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    source = json.loads(
        checked(TABLE / "WallAndHeader.json", DIGESTS["WallAndHeader.json"])
    )
    tally = Counter()
    for wall in source["walls"]:
        n, db = wall["end_bars"]
        h = wall["end_hoops"]
        tally[
            (
                wall["length_mm"],
                wall["end_zone_mm"],
                n,
                db,
                h["hoop_mm"],
                h["spacing_mm"],
                h["link_mm"],
            )
        ] += 1
    result = []
    for r in table("WallZones", 60):
        w = 600.0
        length, d, c, h, s, db, g, plate = (
            float(r[k])
            for k in (
                "length_mm",
                "end_length_mm",
                "cover_mm",
                "hoop_mm",
                "pitch_mm",
                "bar_mm",
                "link_grid_mm",
                "plate_mm",
            )
        )
        n, i, j, count = (
            int(r[k]) for k in ("end_bars", "model_nw", "model_nd", "piers")
        )
        assert tally.pop((length, d, n, db, h, s, g)) == count
        assert n % 2 == 0 and (i, j) == tuple(
            math.ceil((q - 2 * c) / g) + 1 for q in (w, d)
        )
        law = section(w, d, c, h, s, db, i, j, n * math.pi * db**2 / 4)
        verify_law(law, r)
        result.append(
            dict(
                storeys=r["storeys"],
                piers=count,
                ends=2 * count,
                pier_mm=length,
                end_mm=d,
                gross_mm=w,
                plate_mm=plate,
                hoop_mm=h,
                pitch_mm=s,
                grid_mm=g,
                proxy_across_width=i,
                proxy_along_end=j,
                proxy_positions=2 * (i + j) - 4,
                bars_per_end=n,
                bar_mm=db,
                bars_per_curtain_assumed=n // 2,
                across_curtains_centre_mm=w - 2 * (c + h) - db,
                along_curtain_centre_mm=(d - 2 * (c + h) - db) / (n / 2 - 1),
                placement="Two rows assumed. Through-plate restraint unverified",
                **law,
            )
        )
    assert not tally and sum(r["ends"] for r in result) == 450
    return result


def bounds(by_beam, wall):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    checks = {
        (r["layout"], r["check"]): float(r["peak_use"])
        for r in table("MemberChecks", 61)
    }
    samples = {
        (r["layout"], r["region"]): float(r["sampled_max_compression"])
        for r in table("Strains", 60)
        if r["material"] == "confined"
    }
    result = []
    for m, rev in CASES.items():
        native = {r["beam"]: float(r["core_use"]) for r in table(m + "Beam", rev)}
        assert (
            set(native) == set(by_beam)
            and max(native.values()) == checks[m, "beam_core"]
        )
        for kind in ("BEAM", "WALL_END_ZONE"):
            beam = kind == "BEAM"
            pairs = (
                [(b, r, native[b]) for b, group in by_beam.items() for r in group]
                if beam
                else [("", r, checks[m, "wall_core"]) for r in wall]
            )
            assert all(0 <= v < 1 for _, _, v in pairs)
            # Published native values have six significant figures. Round upward
            # for positive ratios below one. Use the archived sample maximum
            # plus a separate one-unit roundoff allowance in the eighth decimal.
            sample = samples[m, kind] + 1e-8
            proxy = max((v + 1e-6) * r["T3_limit"] for _, r, v in pairs)
            out = dict(
                layout=m,
                region=kind,
                native_source="Corner bar" if beam else "Web and end panels",
                T3_native_ratio=max(v for _, _, v in pairs),
                native_strain_upper=proxy,
                sampled_compression=samples[m, kind],
                native_over_plain_peak_upper=proxy / 0.002,
                sampled_over_plain_peak=sample / 0.002,
                native_over_plain_loss_upper=proxy / 0.006,
                sampled_over_plain_loss_upper=sample / 0.006,
            )
            for field in (
                "outer_only_peak",
                "outer_only_limit",
                "conditional_limit_floor",
            ):
                use, beam_id = max(
                    ((v + 1e-6) * r["T3_limit"] / r[field], b) for b, r, v in pairs
                )
                out["native_over_" + field + "_upper"] = use
                out["sample_over_" + field + "_upper"] = sample / min(
                    r[field] for _, r, _ in pairs
                )
                if field == "conditional_limit_floor":
                    out["beam_setting_native_bound"] = beam_id
            result.append(out)
    return result


def main(folder):
    """[REF docs/source/docs/validation/20261231_REVIEW62/restraint62.py.md]"""
    detail, by_beam = beams()
    wall = walls()
    checks = bounds(by_beam, wall)
    folder.mkdir(parents=True, exist_ok=False)
    for name, data in (
        ("BeamRestraint62", detail),
        ("WallRestraint62", wall),
        ("RestraintBounds62", checks),
    ):
        with (folder / (name + ".csv")).open(
            "x", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
            writer.writeheader()
            for r in data:
                writer.writerow(
                    {
                        k: round(v, 12) if isinstance(v, float) else v
                        for k, v in r.items()
                    }
                )
        print(name, len(data))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        sys.exit("Use python -B restraint62.py NEW_DIRECTORY with assertions enabled")
    main(Path(sys.argv[1]))
