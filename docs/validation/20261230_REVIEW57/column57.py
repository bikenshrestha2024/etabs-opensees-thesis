"""Fixed-action confinement comparison. No changes to any model.

[REF docs/source/docs/validation/20261230_REVIEW57/column57.py.md]
[REF README_column.md]
"""

import argparse
import json
import math
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20261230_REVIEW56"))
import itertools

import confined_frame56 as cf
from frame55 import positions
from frame56 import A, audit, checked, hoop, np, old, psutil, save

from components.sections import mander_confinement as mc


def inputs(root):
    t = root / "OutriggerBeams/T3/Tables"
    p = root / "Study56/Review"
    secs = {
        r["id"]: r
        for r in checked(
            t / "Sections.csv",
            "6bb4aef69712717e42ace75f587ebde9cae6ee7cc3d615431dd45d12362d54d1",
        )
        if r["kind"] == "COLUMN"
    }
    tmap = {
        r["member"]: r["matched_id"]
        for r in checked(
            t / "Map.csv",
            "9005f700fd9be230ba8d85899f227c3981bbd9f31e86ae0064178a345a74ba4d",
        )
        if r["kind"] == "COLUMN"
    }
    assert len(tmap) == 450 and set(tmap.values()) == set(secs)
    data = checked(
        p / "FrameColumns56.csv",
        "6a90ff51b958b0fdbd221953dcf2552e16831e1e6bd52b23f14cce39c7b6e927",
    )
    update = checked(
        p / "FrameTransition56.csv",
        "3cea8d8cbaa3108b3b854ce91b601c0ff653d4b1486cec311ca9b70ccfbdda29",
    )
    table = {r["column"]: r.copy() for r in data}
    for r in update:
        assert table[r["column"]]["storey"] == r["storey"] == "13"
        table[r["column"]].update(r)
    assert len(update) == 18 and set(tmap) == set(table)
    recorded = checked(
        p / "ConfinedRecorded56.csv",
        "78116d85b7177929245d0ac82b233b0135957d3688258bc2d7c74e693c89abd1",
    )
    base = checked(
        p / "ConfinedBase56.csv",
        "c5ff5f08e6f5526de2df716f28d5fd270ee9f4347a68e77708348f7a8c6b5d0e",
    )
    return secs, tmap, table, recorded, base


def schedule(level):
    # Eight real support lines. No fictitious bar when reducing the transverse area.
    return {12: (65, 12), 13: (60, 12), 14: (70, 12), 25: (65, 12)}.get(level, (90, 16))


def card(width, n, grade, s, inner, fco, mode):
    # Review 56 effectiveness convention, plus true principal gaps and full steel sensitivity.
    d = width - 96
    support = positions(n // 4 + 1, 8)
    index = list(map(int, support.split()))
    dx = (width - 152) / (n // 4)
    gaps = [(k - j) * dx - 40 for j, k in itertools.pairwise(index)] * 4
    assert min(gaps) >= 40 and len(gaps) == 28
    h = max(gaps) + 40 + 40 + 32
    assert h <= 300
    rho = (2 * A(16) + 6 * A(inner)) / (s * d)
    equiv = 2 + 6 * (inner / 16) ** 2
    det = cf.rectangular_confinement_from_detailing(
        width_mm=width,
        depth_mm=width,
        cover_mm=40,
        hoop_diameter_mm=16,
        hoop_spacing_mm=s,
        longitudinal_bar_diameter_mm=40,
        bars_along_width=8,
        bars_along_depth=8,
        legs_x=equiv,
        legs_y=equiv,
        fco_mpa=fco,
        fyh_mpa=550,
        eps_co=0.002,
        hoop_ultimate_strain=0.06,
        ecu_coefficients=(0.6,),
    )
    assert math.isclose(det["rho_x"], rho)
    if mode == "Principal gaps":
        ke = mc.confinement_effectiveness_rectangular(
            d, d, s - 16, gaps, n * A(40) / d**2
        )
    else:
        ke = det["ke"]
    fcc = mc.confined_peak_strength(fco, ke * rho * 550)
    ecc = mc.confined_peak_strain(0.002, fco, fcc)
    ecu = mc.ultimate_strain_energy_balance(2 * rho, 550, 0.06, fcc, coefficient=0.6)
    if mode != "Principal gaps":
        assert math.isclose(ecc, det["eps_cc"]) and math.isclose(
            ecu, det["eps_cu_by_coefficient"]["0.6"]
        )
        if inner == 16:
            z = cf.build(width, n, grade, s, 16, 8, 40, 550, fco, n * A(40), "uniform")
            assert math.isclose(z["eps_cu"], ecu) and math.isclose(z["fcc_MPa"], fcc)
    return {
        "size_mm": width,
        "bars": n,
        "grade_MPa": grade,
        "pitch_mm": s,
        "link_mm": 16,
        "cross_mm": inner,
        "legs": 8,
        "leg_area_mm2": rho * s * d,
        "positions": support,
        "h_mm": h,
        "area_steel_mm2": n * A(40),
        "core_dimension_mm": d,
        "fco_MPa": fco,
        "Ec_MPa": fco * 1000,
        "ke": ke,
        "pressure_MPa": ke * rho * 550,
        "fcc_MPa": fcc,
        "eps_cc": ecc,
        "eps_cu": ecu,
    }


def t3(sec, rec):
    key = sec["id"]
    oldcards = [x for x in rec if x["cage"] == key]
    assert len(oldcards) == 9
    fl = json.loads(sec["fibres_y_z_mm_area_mm2"])
    n = len(fl)
    assert int(sec["bars"]) == n
    l = int(float(sec["link_mm"]))
    s = int(float(sec["pitch_mm"]))
    m = int(sec["legs_y"])
    z = cf.build(1300, n, 45, s, l, m, 36, 550, 36, sum(a[2] for a in fl), "T3")
    for item in oldcards:
        assert all(
            math.isclose(z[q], float(item[q]))
            for q in [
                "area_steel_mm2",
                "eps_cc",
                "eps_cu",
                "fcc_MPa",
                "legs",
                "link_mm",
                "pitch_mm",
            ]
        )
    edge = max(y for y, _, _ in fl)
    coords = sorted(
        (x, round(math.sqrt(4 * ar / math.pi))) for x, y, ar in fl if y == edge
    )
    assert len(coords) == m
    h = max(
        v - u + (a + b) / 2 + 2 * l for (u, a), (v, b) in itertools.pairwise(coords)
    )
    z.update(
        cross_mm=l,
        leg_area_mm2=m * A(l),
        positions=" / ".join(str(x) for x, a in coords),
        h_mm=h,
    )
    return z


def summary(z, key, mode, qty, target):
    row = {
        k: z[k]
        for k in (
            "size_mm",
            "bars",
            "grade_MPa",
            "area_steel_mm2",
            "pitch_mm",
            "link_mm",
            "cross_mm",
            "legs",
            "leg_area_mm2",
            "positions",
            "h_mm",
            "core_dimension_mm",
            "fco_MPa",
            "Ec_MPa",
            "ke",
            "pressure_MPa",
            "fcc_MPa",
            "eps_cc",
            "eps_cu",
        )
    }
    cc, cu = row["eps_cc"], row["eps_cu"]
    good = cu > cc
    x = np.linspace(0, min(cc, cu), 257)
    assert min(np.diff(cf.core(row, x))) >= 0 and cf.core(row, cu + 1e-10) == 0
    if good:
        assert math.isclose(float(cf.core(row, cc)), row["fcc_MPa"])
        assert max(np.diff(cf.core(row, np.linspace(cc, cu, 257)))) <= 1e-12
    d = row["core_dimension_mm"]
    area = row["area_steel_mm2"]

    def net(e):
        return (
            float(cf.core(row, e)) * (d * d - area)
            + float(cf.plain(row, e)) * (row["size_mm"] ** 2 - d * d)
            + float(cf.steel(e)) * area
        ) / 1000

    return dict(
        card=key,
        geometry=mode,
        columns=qty,
        **row,
        post_peak_strain=cu - cc,
        peak_reachable=int(good),
        MPa_at_cutoff=float(cf.core(row, cu)),
        max_saved_strain=target,
        MPa_at_saved_strain=float(cf.core(row, target)),
        net_at_saved_strain_kN=net(target),
        net_at_002_kN=net(0.002),
    )


def cards_for(secs, tmap, table, rec):
    target = max(float(r["core_strain"]) for r in rec)
    assert 0 < target < 0.002
    out = []
    for key, z in secs.items():
        out.append(
            summary(
                t3(z, rec), key, "T3 historical", Counter(tmap.values())[key], target
            )
        )
    variants = Counter()
    ids = {}
    for name, r in table.items():
        b, n, g, level = map(int, [r["size_mm"], r["bars"], r["fck_MPa"], r["storey"]])
        for label, s, inner in [
            ("R56", int(r["pitch_mm"]), 16),
            ("R57", *schedule(level)),
        ]:
            variants[label, b, n, g, s, inner] += 1
            ids[label, name] = f"{label}_{b}_{n}_{s}_{inner}"
    for (label, b, n, g, s, inner), qty in variants.items():
        for fco in [40, 50] if g == 50 else [36]:
            for mode in ("Project gaps", "Principal gaps"):
                z = card(b, n, g, s, inner, fco, mode)
                out.append(
                    summary(z, f"{label}_{b}_{n}_{s}_{inner}", mode, qty, target)
                )
    assert all(x["peak_reachable"] for x in out if not x["card"].startswith("R56_"))
    return out, ids


def members(cards, ids, table, tmap):
    lookup = {
        r["card"]: r
        for r in cards
        if r["fco_MPa"] != 50 and r["geometry"] != "Principal gaps"
    }
    result = []
    for name, r in table.items():
        for job, card_id in [
            ("T3", tmap[name]),
            ("R56", ids["R56", name]),
            ("R57", ids["R57", name]),
        ]:
            z = lookup[card_id]
            b, g, s, l, a = (
                z["size_mm"],
                z["grade_MPa"],
                z["pitch_mm"],
                z["link_mm"],
                z["cross_mm"],
            )
            # T3 uses the actual outer bar centroid rather than inferring it from the link.
            d = (
                b / 2 + float(z["positions"].split(" / ")[-1])
                if job == "T3"
                else b - 76
            )
            v = float(r["V_clear_kN"])
            t = float(r["T_kNm"])
            vt = hoop(
                b, b, d, 2 * d - b, 2 * d - b, v, t, l, z["leg_area_mm2"] / A(l), s
            )
            ash = max(0.18 * ((b / (b - 80)) ** 2 - 1), 0.05) * s * z["h_mm"] * g / 415
            p = float(r["N_max_hist_kN"])
            lin = float(r["N_linear_max_kN"])
            ratio = p * 1000 / (0.4 * b * b)
            row = dict(
                study=job,
                storey=int(r["storey"]),
                column=name,
                card=card_id,
                size_mm=b,
                bars=z["bars"],
                grade_MPa=g,
                hoop_mm=l,
                cross_mm=a,
                pitch_mm=s,
                legs=z["legs"],
                peak_reachable=z["peak_reachable"],
                h_mm=z["h_mm"],
                h_over300=int(z["h_mm"] > 300),
                Ash_req_mm2=ash,
                Ash_use=ash / A(a),
                Ash550_use=ash * 415 / (550 * A(a)),
                V_clear_kN=v,
                T_kNm=t,
                **vt,
                peak_job=r["peak_job"],
                P_kN=p,
                P_linear_kN=lin,
                gross_MPa=p * 1000 / b**2,
                apparent_gross_over_fco=0.4 * ratio / z["fco_MPa"],
                apparent_gross_over_fcc=0.4 * ratio / z["fcc_MPa"],
                ref040_fck=ratio / g,
                ref040_fcc_noncode=ratio / z["fcc_MPa"],
                at_target075_required_peak_MPa=ratio / 0.75,
                ref040_linear_fck=ratio / g * lin / p,
                ref040_linear_fcc_noncode=ratio / z["fcc_MPa"] * lin / p,
                net_002_uniform_use=p / z["net_at_002_kN"],
                net_saved_uniform_use=p / z["net_at_saved_strain_kN"],
            )
            if job == "R57":
                assert (
                    max(row["Ash_use"], row["vt_use"]) <= 1
                    and row["h_over300"] == 0
                    and s <= 100
                )
            if job == "R56":
                assert math.isclose(
                    row["vt_use"],
                    float(r["vt60" if r["storey"] == "13" else "proposed_vt"]),
                )
            result.append(row)
    return result


def history(root, secs, tmap, rec, base, cards, ids):
    src = checked(cf.PUBLIC / "REVIEW_55/FrameSources55.csv", cf.S55)
    base53 = [r for r in cf.ax.previous("ColumnBase53") if r["option"] == "1400-56Ø40"]
    evidence = []
    comparison = []
    past = {
        (r["job"], r["column"]): r
        for r in base
        if r["basis"] == "Recorded" and r["concrete"] == "Net"
    }
    basecols = [
        (x, y, A(40))
        for i in range(14)
        for p in [-624 + i * 1248 / 14]
        for x, y in ((p, -624), (624, p), (-p, 624), (-624, -p))
    ]
    alternatives = [r for r in cards if r["card"] == "R57_1400_56_90_16"]
    assert len(alternatives) == 4
    cache = {}
    for case in old.sources(root):
        assert (
            psutil.virtual_memory().available > 4.25 * 2**30
            and shutil.disk_usage(root).free > 18 * 2**30
        )
        loaded = old.load(root, case)
        job = case["job"]
        tags, g, _, full, _, _, matrix, _, _, start, h = loaded
        (pin,) = [q for q in src if q["job"] == job and q["family"] == "Column"]
        audit.sha(h / pin["filename"], pin["sha256"])
        audit.sha(h / "Full_Recorder_Index.json", pin["index_sha256"])
        designs = audit.read(h.parent.parent / "Reinforcement_Design.json")
        links = {
            n: tags[tag]["matched_id"]
            for tag, n in zip(g["tags"], g["members"], strict=True)
        }
        assert len(links) == 450 and links == tmap
        for key, z in secs.items():
            q = designs["sections"][key]
            assert all(str(q[k]) == str(v) for k, v in z.items() if k != "id")
        rows = cf.history(loaded, case)
        oldrec = [r for r in rec if r["job"] == job]
        assert [{k: str(v) for k, v in q.items()} for q in rows] == oldrec
        refs = {r["column"]: r for r in base53 if r["job"] == job}
        forces = cf.ax.reactions(h, matrix[:, 0], refs)
        evidence.append(
            {
                "job": job,
                "finished_sha256": case["finished_sha256"],
                "material_sha256": rows[0]["material_sha256"],
                "index_sha256": pin["index_sha256"],
                "native_sha256": pin["sha256"],
                "identical_columns": len(links),
                "states": len(matrix),
                "max_core_strain": max(r["core_strain"] for r in rows),
                "max_cover_strain": max(r["cover_strain"] for r in rows),
                "max_core_stress_MPa": max(r["core_max_MPa"] for r in rows),
                "peak_core_ratio": max(r["core_max_MPa"] / r["fcc_MPa"] for r in rows),
                "max_cutoff_use": max(r["core_loss_use"] for r in rows),
            }
        )
        for j, tag in enumerate(g["tags"]):
            if full["storey_of"][str(tag)] != 0:
                continue
            name = g["members"][j]
            assert ids["R57", name] == "R57_1400_56_90_16"
            key = links[name]
            n = matrix[:, 1 + j]
            fz, mx, my = forces[name]
            np.testing.assert_allclose(
                fz - n, float(refs[name]["support_weight_kN"]), atol=0.0001, rtol=0
            )
            demand = abs(mx) + abs(my)
            for z, pts in [cf.catalogue[key]] + [(r, basecols) for r in alternatives]:
                uid = (
                    z.get("card", key),
                    z["fco_MPa"],
                    z.get("geometry", "T3 historical"),
                )
                if uid not in cache:
                    cache[uid] = cf.curves(z, pts, True, False)
                curves = cache[uid]
                assert all(n.min() > x.min() and n.max() < x.max() for x, y in curves)
                resistance = np.minimum(*[np.interp(n, x, y) for x, y in curves])
                use = demand / resistance
                i = int(use.argmax())
                a = int(n.argmax())
                if uid[0] == key:
                    assert math.isclose(use[i], float(past[job, name]["pmm_reference"]))
                comparison.append(
                    {
                        "job": job,
                        "column": name,
                        "card": uid[0],
                        "fco_MPa": uid[1],
                        "geometry": uid[2],
                        "states": len(n),
                        "Pmax_kN": n[a],
                        "axial_record_s": start + matrix[a, 0],
                        "My_at_Pmax_kNm": -my[a],
                        "Mz_at_Pmax_kNm": mx[a],
                        "pmm_at_Pmax": use[a],
                        "net_uniform_002_use": n[a] / curves[0][0][-1],
                        "pmm_reference": use[i],
                        "record_s": start + matrix[i, 0],
                        "compression_kN": n[i],
                        "My_kNm": -my[i],
                        "Mz_kNm": mx[i],
                        "smaller_moment_kNm": resistance[i],
                    }
                )
    assert (
        len(evidence) == 9
        and len(comparison) == 810
        and sum(r["states"] for r in comparison) == 431496 * 5
    )
    return evidence, comparison


def run(root, dest, write):
    secs, tmap, table, rec, base = inputs(root)
    cards, ids = cards_for(secs, tmap, table, rec)
    result = members(cards, ids, table, tmap)
    for key in ("T3", "R56", "R57"):
        rs = [r for r in result if r["study"] == key]
        for k in (
            "h_mm",
            "Ash_use",
            "vt_use",
            "ref040_fck",
            "ref040_fcc_noncode",
            "net_002_uniform_use",
        ):
            peak = max(rs, key=lambda x: x[k])
            print(
                key,
                k,
                peak[k],
                peak["column"],
                sum(r[k] > (300 if k == "h_mm" else 1) for r in rs),
            )
        print(key, "premature", sum(1 - x["peak_reachable"] for x in rs))
    evidence, comparison = history(root, secs, tmap, rec, base, cards, ids)
    for mark in ("T3 historical", "Principal gaps", "Project gaps"):
        for fc in [36, 40, 50]:
            a = [r for r in comparison if r["geometry"] == mark and r["fco_MPa"] == fc]
            if a:
                print(
                    mark,
                    fc,
                    max(x["pmm_reference"] for x in a),
                    max(x["net_uniform_002_use"] for x in a),
                )
    assert not any(k.startswith("openseespy") for k in sys.modules)
    for label, rows in [
        ("Cards", cards),
        ("Members", result),
        ("Base", comparison),
        ("Evidence", evidence),
    ]:
        path = dest / f"Column{label}57.csv"
        print(path, len(rows))
        if path.exists():
            assert audit.rows(path) == [{k: str(v) for k, v in q.items()} for q in rows]
        elif write:
            save(path, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    run(args.outputs.resolve(), args.destination.resolve(), args.write)
