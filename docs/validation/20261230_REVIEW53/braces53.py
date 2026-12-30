"""Offline CHS and receiver sensitivity at fixed recorded forces. No analysis or queue calls.

Run python -B docs/validation/20261230_REVIEW53/braces53.py OUTPUTS NEW_DESTINATION
[REF docs/source/docs/validation/20261230_REVIEW53/braces53.py.md]
[REF README_braces.md, docs/validation/20261230_OUTRIGGER_BEAMS/brace_sensitivity.py]
"""

import csv
import hashlib
import io
import math
import sys
from collections import Counter
from functools import lru_cache
from operator import itemgetter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PUB = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
sys.path[:0] = [str(ROOT), str(ROOT / "docs/validation/20261230_OUTRIGGER_BEAMS")]
import brace_sensitivity as br
from screen_sizes import tube

from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.annex_b_steel_detailing import concentric_brace_slenderness

if not __debug__:
    raise RuntimeError("Enable assertions")
PINS = {
    "REVIEW_45/ReviewChecks": "90f331ee4a6b27f56274602c66885431970f6a8675525ad9cbdc57a1f457fa0d",
    "REVIEW_50/Impact": "b64c1e683e69899590142ee9f57cef5720fb1b26c02c269343d8057dfa689bba",
    "T1_INTERACTION/ClosedChecks": "4708864b0211bb273d4587296e6c14d780b96876456bfc1d9f048189d4484bfa",
    "REVIEW_52/Members": "a52bcb1b36d22471459ec2883ebab617bce56ece55ff51aa975a63cef72e07de",
    "REVIEW_52/Receivers": "243b6f0f8289253c724fdbd7b24bcf2722f192e7382d61e7df8d6994014d164c",
    "REVIEW_52/BracePairs": "3cef6257056d7304da643ccb3385f09df0894bea4cd2f657400627ebc5bc6c25",
    "REVIEW_50/BracePairs": "15daf6523e34e8bcbc3bb8165efa53d58ae8be430982aa74a2b9a4b9eebf8a65",
}
SIZES = [
    (d, t)
    for d, walls in (
        (406.4, (20, 21, 22, 24, 25, 26)),
        (419.1, (20, 24, 25)),
        (457, (18, 19, 20, 21, 22, 22.2, 23, 24)),
        (457.2, (21, 22)),
        (482.6, (20, 21)),
        (508, (18, 19, 20, 21, 22, 24)),
    )
    for t in walls
]
L = math.hypot(3, 3.8)


def checked(key):
    raw = (PUB / (key + ".csv")).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == PINS[key], key
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def demands():
    """Keep one axial envelope in each sign per completed braced interval."""
    result = []

    def add(study, layout, motion, axis, part, leg, kind, force, source, basis):
        assert math.isfinite(force) and force > 0
        result.append(
            {
                "study": study,
                "layout": layout,
                "event": motion,
                "axis": axis,
                "part": part,
                "leg": leg,
                "action": kind,
                "demand_kN": force,
                "source": source + ".csv",
                "basis": basis,
            }
        )

    key = "REVIEW_45/ReviewChecks"
    for r in checked(key):
        if r["key"] in ("brace_tension", "brace_compression"):
            assert r["unit"] == "kN" and r["method"] == "NLTHA"
            add(
                "P36",
                r["layout"],
                r["earthquake"],
                r["direction"],
                r["part"],
                r["object"],
                r["key"][6:],
                float(r["demand"]),
                key,
                "Direct force",
            )
    key = "T1_INTERACTION/ClosedChecks"
    base = tube((406.4, 20))
    for r in checked(key):
        if not r["key"].startswith("brace_design_"):
            continue
        _, layout, event, axis, _state, part = r["job"].split("_")
        name = "L5R40" if r["job"].startswith("L5") else "Original" if layout == "M5" else "Common"
        kind = r["key"].removeprefix("brace_design_")
        force = float(r["ratio"]) * base["design_" + kind + "_kN"]
        add(
            name,
            layout,
            event,
            axis,
            part,
            r["object"],
            kind,
            force,
            key,
            "Design ratio times curve b CHS 406.4 x 20 strength",
        )
    key = "REVIEW_50/Impact"
    for r in checked(key):
        if (r["study"], r["layout"], r["event"], r["method"], r["member"]) != (
            "L5R40",
            "M5",
            "Kocaeli",
            "NLTHA",
            "Brace",
        ):
            continue
        if r["check"] not in ("Design tension reference", "Design compression reference"):
            continue
        kind = r["check"].split()[1]
        force = float(r["ratio"]) * base["design_" + kind + "_kN"]
        add(
            "L5R40",
            "M5",
            "Kocaeli",
            r["axis"],
            r["part"],
            r["location"].split()[-1],
            kind,
            force,
            key,
            "Design ratio times curve b CHS 406.4 x 20 strength",
        )
    key = "REVIEW_52/Members"
    raw = checked(key)
    for kind in ("compression", "tension"):
        items = [r for r in raw if r["key"] == "brace_design_" + kind]
        assert len(items) == len({r["member"] for r in items}) == 112
        assert all(
            math.isclose(float(r["capacity"]), tube((406.4, 21))["design_" + kind + "_kN"]) for r in items
        )
        peak = max(items, key=lambda r: float(r["demand"]))
        add(
            "B21", "M5", "Gorkha", "XY", "1", peak["member"], kind, float(peak["demand"]), key, "Direct force"
        )
    keys = Counter(tuple(r[k] for k in ("study", "layout", "event", "axis", "part")) for r in result)
    assert len(keys) == 41 and set(keys.values()) == {2}
    assert (
        len({tuple(r[k] for k in ("study", "layout", "event", "axis", "part", "action")) for r in result})
        == 82
    )
    return result


def braces(records):
    assert rd.BRACE_FY == 345 and rd.CHS_OVERSTRENGTH == 1.25
    T, C = (max(r["demand_kN"] for r in records if r["action"] == k) for k in ("tension", "compression"))
    for d, t in SIZES:
        spec = tube((d, t), L)
        k = concentric_brace_slenderness(
            brace_type="Inverted V",
            brace_length_mm=L * 1000,
            effective_length_factor=1.0,
            radius_gyration_mm=math.sqrt(d * d + (d - 2 * t) ** 2) / 4,
            E_mpa=200000,
            fy_mpa=345,
        )
        assert math.isclose(k["slenderness"], spec["slenderness"])
        td, cd = rd.brace_strengths(
            spec["area_mm2"], k["slenderness"], 345, rd.brace_curve(f"{d:g}*{t:g} CHS")
        )
        assert math.isclose(td, spec["design_tension_kN"]) and math.isclose(cd, spec["design_compression_kN"])
        # Project §D1.1a sensitivity. Do not classify by the rounded display limit 24.6.
        local = 0.053 * 200000 / (1.25 * 345)
        push = spec["expected_compression_kN"]
        pull = spec["expected_tension_kN"]
        assert math.isclose(spec["apex_AISC_kN"], (pull - 0.3 * push) * 3.8 / L)
        yield_force = td * rd.BRACE_GAMMA
        yield {
            "diameter_mm": d,
            "wall_mm": t,
            "area_mm2": spec["area_mm2"],
            "mass_kg_m": spec["mass_kg_m"],
            "KLr": k["slenderness"],
            "KLr_limit": k["upper_inclusive"],
            "D_t": d / t,
            "D_t_limit": local,
            "yield_kN": yield_force,
            "design_tension_kN": td,
            "design_compression_kN": cd,
            "recorded_T_kN": T,
            "recorded_C_kN": C,
            "yield_ref": T / yield_force,
            "tension_ref": T / td,
            "compression_ref": C / cd,
            "reference_and_geometry_within": max(T / td, C / cd, d / t / local) <= 1
            and k["slenderness_pass"],
            "expected_T_kN": pull,
            "expected_C_kN": push,
            "apex30_kN": spec["apex_AISC_kN"],
            "apex0_kN": spec["apex_no_credit_kN"],
            "horizontal30_kN": (pull + 0.3 * push) * 3 / L,
            "horizontal0_kN": pull * 3 / L,
            "scope": "Fixed force screen and conditional D/t. No revised building response",
        }


def inventory(outputs):
    pins = {
        br.SOURCE: "0f4d7255912f61b190a788f05f7c9e253add6098a7c7ae03e02cdae17b7a4ded",
        outputs
        / br.STUDY
        / "Linear/T1_M5_AISC.json": "995ced998d098c1edb832910dfe7d3b4b66f0a20e02ca704a55105721d59cbc4",
        outputs
        / br.STUDY
        / "Prepared/OutriggerBeamsT1_M5_Gorkha_XY_ULS_1/M5_Gorkha_XY_ULS_1/Reinforcement_Design.json": "88c2847c966ae2ffb71a93ef4c3447ffebdac7c7aeb0cbefdca645b60d79d3c2",
    }
    for file, pin in pins.items():
        assert hashlib.sha256(file.read_bytes()).hexdigest() == pin
    span, zones, cages = br.read_inputs(outputs)
    pitch = {r["beam"]: r for r in checked("REVIEW_52/Receivers")}
    assert len(pitch) == len(span) == 56 and sum(int(r["zones75"]) for r in pitch.values()) == 74
    assert max(float(r["max_abs_P_kN"]) for r in span.values()) == 0
    saved = {}
    for (b, z), cage in cages.items():
        saved[b, z] = {
            "faces": tuple(br.faces(cage)),
            "link": float(cage["link_mm"]),
            "legs": int(cage["legs_y"]),
            "pitch": 75 if z in pitch[b]["zones75_list"].split() else 100,
        }
    return span, zones, saved, pitch


def pairs(span):
    seen = set()
    for review in ("REVIEW_50", "REVIEW_52"):
        for r in checked(review + "/BracePairs"):
            key = (r["model"], r["beam"])
            assert key not in seen and key[1] in span
            seen.add(key)
            value = (float(r["leg_a_kN"]) + float(r["leg_b_kN"])) * 3.8 / L
            assert math.isclose(float(r["down_kN"]), value, abs_tol=0.0001)
            yield dict(
                r,
                motion="Gorkha XY",
                part=1,
                residual_horizontal_abs_kN=abs(float(r["leg_a_kN"]) - float(r["leg_b_kN"])) * 3 / L,
                scope="Simultaneous legs at peak downward pull, not a horizontal envelope",
            )
    assert len(seen) == 168


@lru_cache(None)
def capacities(width, depth, top, bottom):
    return tuple(
        float(rc.moment_capacity(rc.beam_curve(width, depth, a, b, 41, 45, 550), 0.0))
        for a, b in ((top, bottom), (bottom, top))
    )


def face(n, dia, w):
    assert dia <= 40
    fit = int((w - 82 + dia) // (2 * dia))
    layers = 1 if n <= fit else 2
    assert n % layers == 0 and n // layers <= fit
    return rc.Face(n, dia, layers)


def name(face):
    return f"{face.count}D{face.diameter:g}/{face.layers}L"


def scenarios():
    for cage in ("Common", "B21"):
        yield cage, 1300, 950, "1150"
    # An unequal depth schedule is kept separate from the uniform depth comparisons.
    yield "R36", 1300, 1175, "dual"
    for col in (1300, 1400):
        for w in range(950, col + 1, 50):
            yield "R32", col, w, "1150"
            if w >= 1150:
                yield "R36", col, w, "1150"
                yield "R36", col, w, "dual"


def receiver(model, scenario, brace, share):
    span, zones, saved, _ = model
    scheme, column, w, depth_rule = scenario
    pull = brace[f"apex{share}_kN"]
    for b, g in span.items():
        # A 3 m arm ends at the centreline without a column deduction in the source.
        left, right = (float(g[k]) for k in ("left_m", "right_m"))
        assert left in (2.35, 3) and right in (2.35, 3)
        a, c = (x - (column - 1300) / 2000 if x == 2.35 else x for x in (left, right))
        clear = a + c
        depth = (
            (1300 if left != right else (1175 if column == 1300 else 1150)) if depth_rule == "dual" else 1150
        )
        assert depth <= 250 * clear + 1e-9 and column <= 1400 and w <= column
        if scheme in ("Common", "B21"):
            faces = {z: saved[b, z]["faces"] for z in br.ZONES}
        else:
            end = face(12 if scheme == "R32" else 14, 32, w)
            bottom = face(18, 32 if scheme == "R32" else 36, w)
            faces = {"START": (end, end), "END": (end, end), "MIDDLE": (end, bottom)}
            for zone, side in faces.items():
                for f, old in zip(side, saved[b, zone]["faces"], strict=True):
                    assert f.area + 1e-6 >= old.area
                    assert (
                        rc.beam_minimum_ratio(45, 550)
                        <= f.area / (w * rc.effective_depth(depth, f, 41))
                        <= rc.BEAM_MAX_RATIO
                    )
                assert min(f.area for f in side) >= 0.5 * max(f.area for f in side)
        moment = {z: capacities(w, depth, *faces[z]) for z in br.ZONES}
        i, m, j = (moment[z] for z in br.ZONES)
        # Cover the original saved gravity plus a separate, explicitly factored self-weight increment.
        added = 1.5 * 25 * (w * depth - 950 * 1150) / 1e6
        original = float(g["gravity_kNm"])
        gravity = original + added * clear**2 / 8
        simple = 4 * 6 * original / (left + right) ** 2 + added * 6 / 2
        flex = (pull * a * c / clear + gravity) / (m[1] + (c * i[0] + a * j[0]) / clear)
        reaction = simple + pull * max(a, c) / clear
        sway = rc.OVERSTRENGTH * max(i[0] + j[1], i[1] + j[0]) / clear
        start, finish = zones[b, "START"], zones[b, "END"]
        prev = (
            rc.OVERSTRENGTH
            * max(
                start["Mr_hogging_kNm"] + finish["Mr_sagging_kNm"],
                finish["Mr_hogging_kNm"] + start["Mr_sagging_kNm"],
            )
            / (left + right)
        )
        for zone in br.ZONES:
            old = zones[b, zone]
            V = max(reaction, old["V_analysis_kN"], old["V_capacity_kN"] + max(0.0, sway - prev) + added * 3)
            T = old["T_kNm"]
            pair = faces[zone]
            if scheme in ("Common", "B21"):
                cage = saved[b, zone]
                link, legs, pitch = cage["link"], cage["legs"], cage["pitch"] if scheme == "B21" else 100
            else:
                link, legs, pitch = 16, 6, 75
            checks = [
                rc._beam_hoop_limits(
                    rd.MESH_SHEAR * V,
                    T,
                    width=w,
                    depth=depth,
                    edge=41,
                    tension=f,
                    fck=45,
                    fy=550,
                    hinge=True,
                    smallest_bar=min(ff.diameter for ff in pair),
                    tie_centre=31,
                )
                for f in pair
            ]
            area = rc.bar_area(link)
            stresses = max(q[0] for q in checks) / rc.table_20(45)
            links = max(q[2] for q in checks) * pitch / (legs * area)
            outer = max(q[3] for q in checks) * pitch / (2 * area)
            spacing = pitch / min(q[4] for q in checks)
            # Independent elastic moment and torsion envelope, conservative for new longitudinal bars.
            extra = float(rc.torsion_moment(T, w, depth))
            elastic = max(
                (old[f"M_{face_name}_kNm"] + extra + added * clear**2 / 8) / M
                for M, face_name in zip(moment[zone], ("hogging", "sagging"), strict=True)
            )
            core = max(flex, stresses, links, outer, spacing)
            yield {
                "storey": g["storey"],
                "beam": b,
                "zone": zone,
                "depth_mm": depth,
                "clear_m": clear,
                "top": name(pair[0]),
                "bottom": name(pair[1]),
                "legs": legs,
                "link_mm": link,
                "pitch_mm": pitch,
                "reaction_kN": reaction,
                "shear_kN": V,
                "T_kNm": T,
                "gravity_kNm": gravity,
                "flex": flex,
                "stress": stresses,
                "link": links,
                "outer": outer,
                "spacing": spacing,
                "elastic": elastic,
                "core": core,
                "peak": max(core, elastic),
            }


def summarize(scenario, brace, share, rows):
    scheme, col, width, rule = scenario
    assert len(rows) == 168 and len({(r["beam"], r["zone"]) for r in rows}) == 168
    row = max(rows, key=lambda r: r["peak"])
    return dict(
        diameter_mm=brace["diameter_mm"],
        wall_mm=brace["wall_mm"],
        residual_pct=share,
        apex_kN=brace[f"apex{share}_kN"],
        cage=scheme,
        column_mm=col,
        width_mm=width,
        depth_rule=rule,
        min_depth_mm=min(r["depth_mm"] for r in rows),
        max_depth_mm=max(r["depth_mm"] for r in rows),
        min_clear_m=min(r["clear_m"] for r in rows),
        within_project_shape=all(width <= r["depth_mm"] for r in rows),
        over_mechanism=len({r["beam"] for r in rows if r["core"] > 1}),
        over_with_elastic=len({r["beam"] for r in rows if r["peak"] > 1}),
        **{
            k: max(r[k] for r in rows)
            for k in ("flex", "stress", "link", "outer", "spacing", "elastic", "core", "peak")
        },
        storey=row["storey"],
        beam=row["beam"],
        zone=row["zone"],
    )


def compare(saved, rows, wall, share):
    assert len(rows) == 168
    for key, col in {
        "flex": "flex",
        "core": "use",
        "stress": "stress",
        "link": "link",
        "outer": "outer",
        "spacing": "pitch",
    }.items():
        for b, r in saved.items():
            assert math.isclose(
                max(q[key] for q in rows if q["beam"] == b), float(r[f"{col}{wall}_{share}"]), rel_tol=1e-10
            )


def check_residual(data, recorded, types):
    """Interpolate only a verified linear stress branch and re-evaluate every zone at the crossing."""
    histories = {
        name: max((r for r in recorded if r["model"] == name), key=lambda x: float(x["down_kN"]))
        for name in ("B21", "T1", "L5")
    }
    for d, t, w in ((457, 22, 1050), (482.6, 21, 1100)):
        (option,) = [r for r in types if (r["diameter_mm"], r["wall_mm"]) == (d, t)]
        for column in (1300, 1400):
            case = ("R32", column, w, "1150")

            def peak(x, option=option, case=case):
                force = option["apex0_kN"] + (option["apex30_kN"] - option["apex0_kN"]) * x / 30
                rows = list(receiver(data, case, {"apex0_kN": force}, 0))
                assert len(rows) == 168
                return force, max(rows, key=itemgetter("peak"))

            zero, lo = peak(0)
            upper, hi = peak(30)
            assert lo["peak"] > 1 > hi["peak"]
            pct = 30 * (lo["peak"] - 1) / (lo["peak"] - hi["peak"])
            limit, at = peak(pct)
            assert all(item["peak"] == item["stress"] for item in (lo, hi, at))
            assert len({(item["beam"], item["zone"]) for item in (lo, hi, at)}) == 1
            assert math.isclose(at["peak"], 1, abs_tol=1e-10)
            assert peak(pct - 0.0001)[1]["peak"] > 1 > peak(pct + 0.0001)[1]["peak"]
            yield dict(
                diameter_mm=d,
                wall_mm=t,
                column_mm=column,
                width_mm=w,
                depth_mm=1150,
                cage="R32",
                apex0_kN=zero,
                peak0=lo["peak"],
                apex30_kN=upper,
                peak30=hi["peak"],
                threshold_pct=pct,
                threshold_kN=limit,
                threshold_use=at["peak"],
                storey=at["storey"],
                beam=at["beam"],
                zone=at["zone"],
                governs="Shear and torsion stress",
                **{k + "_peak_down_kN": r["down_kN"] for k, r in histories.items()},
                scope="Fixed forces. Paired pulls from separate Gorkha XY runs only. No candidate history.",
            )


def tables(outputs):
    data = inventory(outputs)
    recorded = list(pairs(data[0]))
    sources = demands()
    types = list(braces(sources))
    summary = []
    detail = []
    for brace in types:
        size = (brace["diameter_mm"], brace["wall_mm"])
        for share in (30, 0):
            overview = []
            for case in scenarios():
                scheme, col, width, rule = case
                if scheme.startswith("R") and not brace["reference_and_geometry_within"]:
                    continue
                rows = list(receiver(data, case, brace, share))
                line = summarize(case, brace, share, rows)
                summary.append(line)
                overview.append(line)
                if (size, scheme) in (((406.4, 20), "Common"), ((406.4, 21), "B21")):
                    compare(data[3], rows, size[1], share)
                # Keep complete zone data for a compact 30% alternative and the wide zero-residual sensitivity.
                if (
                    (size == (482.6, 21) and scheme == "R32" and width == 1100)
                    or size == (457, 22)
                    and (scheme, width, rule)
                    in (
                        ("R32", 1050, "1150"),
                        ("R36", 1300, "dual"),
                    )
                ):
                    for z in rows:
                        detail.append(
                            dict(
                                diameter_mm=size[0],
                                wall_mm=size[1],
                                residual_pct=share,
                                cage=scheme,
                                column_mm=col,
                                width_mm=width,
                                **z,
                            )
                        )
            for line in overview[:2]:
                brace[line["cage"] + "_over" + str(share)] = line["over_mechanism"]
                brace[line["cage"] + "_max" + str(share)] = line["core"]
            good = [r for r in overview if r["cage"].startswith("R") and r["peak"] <= 1]
            for label, group in (("project", [r for r in good if r["within_project_shape"]]), ("any", good)):
                key = f"{label}{share}"
                answer = "Not screened"
                if brace["reference_and_geometry_within"]:
                    answer = "None in grid"
                    if group:
                        r = min(
                            group, key=lambda r: (r["width_mm"], r["max_depth_mm"], r["column_mm"], r["peak"])
                        )
                        answer = f"{r['width_mm']} x {r['min_depth_mm']}"
                        if r["min_depth_mm"] != r["max_depth_mm"]:
                            answer += f"/{r['max_depth_mm']}"
                        answer += f" {r['cage']} C{r['column_mm']}"
                brace[key] = answer
    assert len(detail) == 2016
    assert len(types) == 27 and len(summary) == 966
    assert sum(t["reference_and_geometry_within"] for t in types) == 11
    assert not any(
        r["within_project_shape"] and r["residual_pct"] == 0 and not r["over_with_elastic"]
        for r in summary
        if r["cage"].startswith("R")
    )
    assert not any(k.startswith("openseespy") for k in sys.modules)
    return {
        "BraceSources53": sources,
        "BraceOptions53": types,
        "BracePairs53": recorded,
        "ReceiverOptions53": summary,
        "ReceiverZones53": detail,
        "ReceiverResidual53": list(check_residual(data, recorded, types)),
    }


def main():
    outputs, dest = (Path(v).resolve() for v in sys.argv[1:])
    assert not dest.is_relative_to(outputs / "OutriggerBeams") and not dest.is_relative_to(
        outputs / "Study42"
    )
    names = (
        "BraceSources53",
        "BraceOptions53",
        "BracePairs53",
        "ReceiverOptions53",
        "ReceiverZones53",
        "ReceiverResidual53",
    )
    assert all(not (dest / (name + ".csv")).exists() for name in names)
    data = tables(outputs)
    assert tuple(data) == names
    for name, rows in data.items():
        path = dest / (name + ".csv")
        dest.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(path.name, len(rows), hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
