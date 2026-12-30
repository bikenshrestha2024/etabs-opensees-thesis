"""Read-only materials and force comparison. No analysis or model changes.

[REF docs/source/docs/validation/20261230_REVIEW56/confined_frame56.py.md]
[REF README_confined_frame.md]
"""

import argparse
import json
import math
import shutil
import sys
from collections import Counter
from pathlib import Path

from frame56 import PUBLIC, S55, audit, ax, checked, np, old, psutil, save

from components.nonlinear_time_history.designed_reinforcement import confined_concrete
from components.sections.column_confinement_option import ASSUMPTIONS
from components.sections.concrete_grade import grade_properties
from components.sections.mander_confinement import (
    rectangular_confinement_from_detailing,
)

ES = 199947.96150188247
REFERENCE = ["Steel02", 550000.0, ES * 1000, 0.02, 20.0, 0.925, 0.0015]
catalogue = {}


def core(section, e):
    # Positive compression magnitudes. No concrete tension.
    eta = np.maximum(e, 0.0) / section["eps_cc"]
    q = section["fcc_MPa"] / section["eps_cc"] / section["Ec_MPa"]
    assert 0.0 < q < 1.0
    r = 1.0 / (1.0 - q)
    return np.where(
        e <= section["eps_cu"], section["fcc_MPa"] * eta * r / (r - 1.0 + eta**r), 0.0
    )


def plain(section, e):
    x = np.maximum(e, 0.0) / 0.002
    return section["fco_MPa"] * np.where(
        x < 1.0, x * (2 - x), np.maximum(0.0, (3.0 - x) / 2.0)
    )


def steel(e):
    s = e * ES / 550
    return 550 * (0.02 * s + 0.98 * s / (1.0 + abs(s) ** 20) ** 0.05)


def build(size, count, grade, pitch, leg_d, legs, tie_db, fyh, fco, area, source):
    properties = grade_properties(f"M{grade}")
    assert (
        properties["eps_c0"] == -0.002 and properties["fc_cylinder_mpa"] == 0.8 * grade
    )
    assert ASSUMPTIONS["hoop_ultimate_strain"] == 0.06
    values = confined_concrete(
        size, size, 40, leg_d, pitch, tie_db, legs, legs, fco, 0.002, fyh, 0.6
    )
    details = rectangular_confinement_from_detailing(
        width_mm=size,
        depth_mm=size,
        cover_mm=40,
        hoop_diameter_mm=leg_d,
        hoop_spacing_mm=pitch,
        longitudinal_bar_diameter_mm=tie_db,
        bars_along_width=legs,
        bars_along_depth=legs,
        legs_x=legs,
        legs_y=legs,
        fco_mpa=fco,
        fyh_mpa=fyh,
        eps_co=0.002,
        hoop_ultimate_strain=0.06,
        ecu_coefficients=(0.6,),
    )
    assert math.isclose(details["fcc_mpa"], values["fcc"])
    b = size - 80 - leg_d
    ac = b**2
    row = {
        "source": source,
        "size_mm": size,
        "bars": count,
        "grade_MPa": grade,
        "tie_bar_basis_mm": tie_db,
        "link_mm": leg_d,
        "pitch_mm": pitch,
        "legs": legs,
        "hoop_MPa": fyh,
        "cover_mm": 40,
        "fco_MPa": fco,
        "Ec_MPa": 2 * fco / 0.002,
        "ke": details["ke"],
        "pressure_MPa": details["effective_lateral_pressure_mpa"],
        "core_dimension_mm": b,
        "restrained_positions": 4 * (legs - 1),
        "area_steel_mm2": area,
        "fcc_MPa": values["fcc"],
        "eps_cc": values["ecc"],
        "eps_cu": values["ecu"],
        "cut_before_peak": int(values["ecu"] < values["ecc"]),
    }
    row.update(
        usable_core_MPa=float(core(row, min(values["ecc"], values["ecu"]))),
        cover_at_loss_MPa=float(plain(row, 0.006)),
    )
    for x, label in [(0.001, "001"), (0.002, "002"), (0.0035, "0035"), (0.006, "006")]:
        co, cc, fs = float(plain(row, x)), float(core(row, x)), float(steel(x))
        force = (cc * (ac - area) + co * (size**2 - ac) + fs * area) / 1000
        unconf = (co * (size**2 - area) + fs * area) / 1000
        row.update(
            {
                f"cover_{label}_MPa": co,
                f"core_{label}_MPa": cc,
                f"net_{label}_kN": force,
                f"unconfined_{label}_kN": unconf,
                f"model_overlay_{label}_kN": force + cc * area / 1000,
            }
        )
    return row


def candidates(dest):
    # Reuse the extended geometry. Keep all 450 member identities distinct.
    src = checked(
        dest / "FrameColumns56.csv",
        "6a90ff51b958b0fdbd221953dcf2552e16831e1e6bd52b23f14cce39c7b6e927",
    )
    more = checked(
        dest / "FrameTransition56.csv",
        "3cea8d8cbaa3108b3b854ce91b601c0ff653d4b1486cec311ca9b70ccfbdda29",
    )
    assert len(src) == 450 and len(more) == 18
    table = {r["column"]: r for r in src}
    table.update({r["column"]: r for r in more})
    assert len(table) == 450
    count = Counter(
        tuple(int(r[k]) for k in ("size_mm", "bars", "fck_MPa", "pitch_mm"))
        for r in table.values()
    )
    result = []
    for (width, bars, fc, s), n in sorted(count.items(), reverse=True):
        for fco in (40, 50) if fc == 50 else (36,):
            for fy in (550, 415):
                label = "Direct 50" if fco == 50 else "Project mapping"
                row = build(
                    width, bars, fc, s, 16, 8, 40, fy, fco, bars * math.pi * 400, label
                )
                row["columns"] = n
                result.append(row)
    for k in (
        "fcc_MPa",
        "usable_core_MPa",
        "core_001_MPa",
        "core_002_MPa",
        "core_0035_MPa",
    ):
        for r in result:
            if r["hoop_MPa"] == 550:
                (p,) = [
                    a
                    for a in result
                    if a["hoop_MPa"] == 415
                    and all(a[x] == r[x] for x in ("bars", "pitch_mm", "fco_MPa"))
                ]
                assert r[k] > p[k], (r[k], p[k], k)
        for fyh in (415, 550):
            for fco in (36, 40, 50):
                a = [
                    r[k]
                    for r in sorted(result, key=lambda x: x["pitch_mm"], reverse=True)
                    if r["hoop_MPa"] == fyh and r["fco_MPa"] == fco
                ]
                assert min(np.diff(a)) >= 0
    return result


def curves(r, bars, confined, overlay):
    # Pure plane-section arithmetic. Reproduce 16x16 core and four cover rectangles.
    size = r["size_mm"]
    half = size / 2
    c = r["core_dimension_mm"] / 2
    rectangles = [
        (16, 16, -c, -c, c, c),
        (2, 32, -half, -half, -c, half),
        (2, 32, c, -half, half, half),
        (16, 2, -c, -half, c, -c),
        (16, 2, -c, c, c, half),
    ]
    points = []
    for ny, nz, ya, za, yb, zb in rectangles:
        dy = (yb - ya) / ny
        dz = (zb - za) / nz
        points.extend(
            (ya + (i + 0.5) * dy, za + (j + 0.5) * dz, dy * dz)
            for i in range(ny)
            for j in range(nz)
        )
    assert math.isclose(sum(p[2] for p in points), size**2)
    steelpos = np.array(bars, dtype=float)
    assert abs(steelpos[:, :2]).max() < c and math.isclose(
        steelpos[:, 2].sum(), r["area_steel_mm2"]
    )
    coords = np.vstack([points, steelpos])
    result = []
    for axis in (0, 1):
        y = coords[:, axis]
        sweep = np.linspace(0.027, 0, 1401)[:, None]
        e = 0.002 - sweep * (half - y) / size
        sig = plain(r, e)
        fn = core if confined else plain
        sig[:, :256] = fn(r, e[:, :256])
        es = e[:, len(points) :]
        sig[:, len(points) :] = steel(es) - (0 if overlay else fn(r, es))
        N = sig @ coords[:, 2] / 1e3
        M = sig @ (coords[:, 2] * y) / 1e6
        assert np.all(np.diff(N) > 0) and abs(M[-1]) < 0.001 and min(M[:-1]) > 0
        result.append((N, M))
    return result


def history(loaded, case):
    tags, group, _, idx, _, _, _, _, _, _, h = loaded
    material = audit.read(h / "Designed_Reinforcement_In_Model.json")
    design = audit.read(
        h.parent.parent / "Reinforcement_Design.json", material["design_sha256"]
    )
    np.testing.assert_allclose(material["steel_law"][1:], REFERENCE[1:])
    assert (
        material["steel_law"][0] == "Steel02"
        and material["frame_cores_confined"]["COLUMN"]
    )
    actual = {q["section_tag"]: q for q in material["layouts"] if q["kind"] == "COLUMN"}
    result = []
    for tag, q in actual.items():
        members = [
            (g, name)
            for g, name in zip(group["tags"], group["members"], strict=True)
            if material["frame_section"][str(g - idx["frame_tag_base"])] == tag
        ]
        (key,) = {tags[g]["matched_id"] for g, _ in members}
        sec = design["sections"][key]
        assert q["core_law"][0] == "Concrete04" and q["core_confined"]
        np.testing.assert_allclose(q["cover_law"][1:], [-36000.0, -0.002, 0.0, -0.006])
        assert (
            q["cover_law"][0] == "Concrete01"
            and q["core_fibres"] == 256
            and q["cover_layers"] == 2
        )
        assert (
            float(sec["legs_y"]) == float(sec["legs_z"])
            and float(sec["cover_mm"]) == 40
        )
        bars = json.loads(sec["fibres_y_z_mm_area_mm2"])
        row = build(
            1300,
            len(bars),
            45,
            q["spacing_mm"],
            q["hoop_mm"],
            int(sec["legs_y"]),
            float(sec["tie_bar_mm"]),
            550,
            36,
            sum(b[2] for b in bars),
            "Recorded",
        )
        assert (q["width_mm"], q["depth_mm"], q["fck_MPa"], q["fco_MPa"]) == (
            1300,
            1300,
            45,
            36,
        )
        np.testing.assert_allclose(
            q["core_law"][1:],
            [-1000 * row["fcc_MPa"], -row["eps_cc"], -row["eps_cu"], 36000000.0],
        )
        names = {name for _, name in members}
        for part in ("Core", "Cover"):
            records = [
                x
                for x in idx["native"]
                if x["file"].startswith(f"Column_Peak_{part}_")
                and x["file"].endswith(f"_{q[part.lower() + '_material_tag']}.out")
            ]
            assert len(records) == 8
            peak = (-1.0, None, None)
            stress = 0.0
            for record in records:
                assert record["channels"] == [
                    part.lower() + "_stress_kN_m2",
                    part.lower() + "_strain",
                ]
                assert names.issubset(record["source"])
                values = np.loadtxt(h / record["file"]).reshape(3, -1, 2)
                assert (
                    values.shape[1] == len(record["source"])
                    and np.isfinite(values).all()
                )
                ix = [j for j, a in enumerate(record["source"]) if a in names]
                ary = -values[0, ix]
                j = ary[:, 1].argmax()
                if ary[j, 1] > peak[0]:
                    peak = (ary[j, 1], record["source"][ix[j]], record["file"])
                stress = max(stress, ary[:, 0].max() / 1000)
            prefix = part.lower()
            row.update(
                {
                    prefix + "_strain": peak[0],
                    prefix + "_column": peak[1],
                    prefix + "_file": peak[2],
                    prefix + "_max_MPa": stress,
                    prefix + "_loss_use": peak[0]
                    / (row["eps_cu"] if part == "Core" else 0.006),
                }
            )
        row.update(
            job=case["job"],
            section=tag,
            cage=key,
            columns=len(members),
            material_sha256=audit.sha(h / "Designed_Reinforcement_In_Model.json"),
        )
        result.append(row)
        catalogue[key] = row, bars
    assert sum(r["columns"] for r in result) == 450
    return result


def at_recorded_strain(current, historical):
    target = max(r["core_strain"] for r in historical)
    assert 0 < target < 0.002
    result = []
    for r in current:
        nominal = r["eps_cc"]
        limit = r["eps_cu"]
        esu = 0.06 * (nominal - 0.004) / (limit - 0.004)
        assert (esu > 0.06) == bool(r["cut_before_peak"])
        seq = np.linspace(0.0, min(nominal, limit), 500)
        assert min(np.diff(core(r, seq))) >= 0
        assert core(r, limit + 1e-9) == 0
        area = r["area_steel_mm2"]
        ac = r["core_dimension_mm"] ** 2
        cover = r["size_mm"] ** 2 - ac
        co = float(plain(r, target))
        cc = float(core(r, target))
        fs = float(steel(target))
        net = (co * cover + cc * (ac - area) + fs * area) / 1000
        unconf = (co * (cover + ac - area) + fs * area) / 1000
        result.append(
            {
                **{
                    k: r[k]
                    for k in (
                        "source",
                        "size_mm",
                        "bars",
                        "pitch_mm",
                        "fco_MPa",
                        "hoop_MPa",
                        "columns",
                        "eps_cc",
                        "eps_cu",
                        "cut_before_peak",
                    )
                },
                "esu_at_peak_order": esu,
                "strain": target,
                "cover_MPa": co,
                "core_MPa": cc,
                "bars_MPa": fs,
                "net_kN": net,
                "unconfined_kN": unconf,
                "gain_pct": 100 * (net / unconf - 1.0),
            }
        )
    return result


def run(outputs, dest):
    current = candidates(dest)
    for r in current:
        if r["size_mm"] == 1400:
            print(
                r["fco_MPa"],
                r["hoop_MPa"],
                r["pitch_mm"],
                r["fcc_MPa"],
                r["core_002_MPa"],
                r["net_002_kN"],
            )
    base53 = [r for r in ax.previous("ColumnBase53") if r["option"] == "1400-56Ø40"]
    records = checked(PUBLIC / "REVIEW_55/FrameSources55.csv", S55)
    historical = []
    comparison = []
    cache = {}
    tests = [q for q in current if q["size_mm"] == 1400 and q["pitch_mm"] == 75]
    bars = [
        (x, y, math.pi * 400)
        for i in range(14)
        for p in [-624 + i * 1248 / 14]
        for x, y in ((p, -624), (624, p), (-p, 624), (-624, -p))
    ]
    for case in old.sources(outputs):
        assert (
            psutil.virtual_memory().available > 4.25 * 2**30
            and shutil.disk_usage(outputs).free > 18 * 2**30
        )
        job = case["job"]
        loaded = old.load(outputs, case)
        tags, g, _, full, _, _, matrix, _, _, start, h = loaded
        (rec,) = [q for q in records if q["job"] == job and q["family"] == "Column"]
        audit.sha(h / "Full_Recorder_Index.json", rec["index_sha256"])
        historical.extend(history(loaded, case))
        refs = {q["column"]: q for q in base53 if q["job"] == job}
        base = ax.reactions(h, matrix[:, 0], refs)
        for j, tag in enumerate(g["tags"]):
            if full["storey_of"][str(tag)] != 0:
                continue
            name = g["members"][j]
            key = tags[tag]["matched_id"]
            n = matrix[:, 1 + j]
            fz, mx, my = base[name]
            np.testing.assert_allclose(
                fz - n, float(refs[name]["support_weight_kN"]), atol=0.0001, rtol=0.0
            )
            demand = abs(mx) + abs(my)
            for r, pts in [catalogue[key]] + [(q, bars) for q in tests]:
                for plain_card in (
                    [False, True]
                    if r["source"] != "Recorded" and r["hoop_MPa"] == 550
                    else [False]
                ):
                    label = "Unconfined comparison" if plain_card else r["source"]
                    for overlay in (False, True):
                        uid = (
                            label,
                            r["fco_MPa"],
                            r["hoop_MPa"],
                            key if label == "Recorded" else "",
                            overlay,
                        )
                        if uid not in cache:
                            cache[uid] = curves(r, pts, not plain_card, overlay)
                        curves2 = cache[uid]
                        assert all(
                            n.min() > a.min() and n.max() < a.max() for a, _ in curves2
                        )
                        moment = np.minimum(*[np.interp(n, x, y) for x, y in curves2])
                        ratio = demand / moment
                        i = int(ratio.argmax())
                        comparison.append(
                            {
                                "job": job,
                                "column": name,
                                "basis": label,
                                "concrete": "Overlay" if overlay else "Net",
                                "fco_MPa": r["fco_MPa"],
                                "hoop_MPa": r["hoop_MPa"],
                                "bars": r["bars"],
                                "width_mm": r["size_mm"],
                                "states": len(n),
                                "axial_limit_kN": curves2[0][0][-1],
                                "axial_use": n.max() / curves2[0][0][-1],
                                "pmm_reference": ratio[i],
                                "record_s": start + matrix[i, 0],
                                "compression_kN": n[i],
                                "My_kNm": -my[i],
                                "Mz_kNm": mx[i],
                                "smaller_moment_kNm": moment[i],
                            }
                        )
        print(job, "checked")
    assert (
        len(comparison) == 2268 and sum(q["states"] for q in comparison) == 431496 * 14
    )
    assert not any(k.startswith("openseespy") for k in sys.modules)
    for key, rows in [
        ("ConfinedFrame", current),
        ("ConfinedRecorded", historical),
        ("ConfinedBase", comparison),
        ("ConfinedStrain", at_recorded_strain(current, historical)),
    ]:
        print(key, len(rows))
        path = dest / (key + "56.csv")
        if path.exists():
            assert audit.rows(path) == [{k: str(v) for k, v in q.items()} for q in rows]
        elif args.write:
            save(path, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    run(args.outputs.resolve(), args.destination.resolve())
