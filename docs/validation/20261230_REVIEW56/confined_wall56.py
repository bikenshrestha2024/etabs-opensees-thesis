"""Separate monotonic end-panel sensitivity at fixed recorded forces.
[REF docs/source/docs/validation/20261230_REVIEW56/confined_wall56.py.md]
[REF README_confined_wall.md, wall56.py]
"""

import argparse
import csv
import math
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20261230_REVIEW55"))
from wall55 import read, root
from wall56 import (
    PLATE,
    PORTAL,
    available,
    cage,
    check,
    edge,
    np,
    rc,
    sha,
    snapshots,
    table,
    weight,
)

from components.nonlinear_time_history.designed_reinforcement import (
    REPORT,
    confined_concrete,
    wall_end_core,
)
from components.nonlinear_time_history.full_recorders import INDEX, read_peaks
from components.nonlinear_time_history.material_source_sets import peer_single_source
from components.nonlinear_time_history.wall_boundary_mapping import (
    peer_boundary_materials,
)
from components.sections.concrete_chang_mander_1994 import tsai_stress
from components.sections.concrete_grade import grade_properties
from components.sections.mander_confinement import (
    rectangular_confinement_from_detailing,
)

S2 = "X12_Z4-6.5_X10-14"
M50 = grade_properties("M50")
EC = M50["Ec_mpa"]
WEB = peer_single_source()["wall_concrete"]
END = peer_boundary_materials()["concrete"]
OPTIONS = ((40, 550), (50, 550), (40, 415), (50, 415))


def historical(row):
    # Reproduce end_zone_hoops with the run's Fe550 instead of the library default Fe500.
    bar = row["end_bars"][1] if row["end_bars"] else row["web_bars"][0]
    hoop = row["end_hoops"]
    if hoop is None:
        b, h = row["thickness_mm"], row["end_zone_mm"]
        pitch = 25 * math.floor(min(min(b, h) / 4, 8 * bar, 100) / 25)
        coefficient = (
            max(0.18 * (b * h / ((b - 80) * (h - 80)) - 1), 0.05) * pitch * 45 / 550
        )
        hoop = next(
            {"hoop_mm": dia, "link_mm": link, "spacing_mm": pitch}
            for dia in (12, 16)
            for link in (300, 250, 200, 150)
            if rc.bar_area(dia) >= coefficient * link
        )
    return wall_end_core(row, bar, hoop, 36, 0.002, 550, 0.6)


def archived():
    pins = {
        x["job"]
        for x in table("REVIEW_54/HistoryInputs54")
        if x["relative"] == "../../SignedCuts/Actions.f64"
    }
    result = []
    for w in table("REVIEW_52/Windows"):
        if w["job"] not in pins:
            continue
        f = root(w)
        done = read(f / "Completed.json")
        check(done["wall_boundaries"] == "ALL_ENDS", w["job"])
        direction = w["job"].split("_")[-3]
        folder = f / "NONLINEAR_RC" / direction
        design = read(f / "Reinforcement_Design.json")
        index = read(folder / INDEX)
        rec = read(folder / REPORT)
        zones = read(f / "Wall_Boundary_Zones.json")
        check(
            rec["design_sha256"] == sha(f / "Reinforcement_Design.json")
            and rec["steel_fy_MPa"] == design["steel_fy_MPa"] == 550
            and zones["model_sha256"] == design["model_sha256"]
            and index["samples"] == int(w["states"]),
            w["job"],
        )
        materials = {
            x["panel_tag"]: x for x in rec["layouts"] if x["kind"].startswith("WALL_")
        }
        by_shell = {str(x["shell_index"]): x["pier_id"] for x in zones["panels"]}
        ref = {r["pier"]: historical(r) for r in design["walls"]}
        check(
            len(by_shell) == 1150
            and set(by_shell.values()) == set(ref)
            and len(ref) == 225,
            "archived zones",
        )
        for shell, pier in by_shell.items():
            web, end = rec["wall_panels_by_shell"][shell]
            actual = materials[end]
            check(
                materials[web]["kind"] == "WALL_WEB"
                and actual["kind"] == "WALL_END_ZONE",
                "card",
            )
            for k, key in (("fcc_MPa", "fcc"), ("eps_cc", "ecc"), ("eps_cu", "ecu")):
                check(math.isclose(actual[k], ref[pier][key], abs_tol=1e-10), pier)
        shell_of = {v: k for k, v in index["wall_shell_tags"].items()}
        readings = []
        plain = []
        digests = {}
        for side, name in enumerate(("First", "Last")):
            file = f"Wall_Peak_{name}_Panel_Strain_5.out"
            digests[name + "_sha256"] = sha(folder / file)
            row, data = read_peaks(folder, file)
            check(
                data.shape == (3, 3200, 3)
                and row["channels"][1] == "strain_vertical"
                and np.isfinite(data).all(),
                "peaks",
            )
            for i, tag in enumerate(row["tags"]):
                shell = shell_of[tag]
                material = materials[rec["wall_edge_panels_by_shell"][shell][side]]
                strain = max(0.0, -data[0, i, 1])
                if material["kind"] == "WALL_WEB":
                    plain.append(strain)
                else:
                    readings.append(
                        (
                            strain,
                            by_shell[shell],
                            int(shell),
                            name,
                            material["eps_cc"],
                            material["eps_cu"],
                        )
                    )
        check(len(plain) == 4100 and len(readings) == 2300, "strain inventory")
        strain, pier, shell, name, ep, eu = max(readings)
        s2 = max(x[0] for x in readings if x[1] == S2)
        result.append(
            dict(
                job=w["job"],
                states=index["samples"],
                end_panels=len(readings),
                web_panels=len(plain),
                unconfined_cube=45,
                web_cylinder=36,
                core_min=min(x["fcc"] for x in ref.values()),
                core_max=max(x["fcc"] for x in ref.values()),
                web_peak_strain=max(plain),
                core_peak_strain=strain,
                pier=pier,
                shell=shell,
                side=name,
                eps_cc=ep,
                eps_cu=eu,
                greatest_fraction_peak=max(x[0] / x[4] for x in readings),
                greatest_fraction_limit=max(x[0] / x[5] for x in readings),
                S2_vertical_strain=s2,
                S2_fcc=ref[S2]["fcc"],
                S2_eps_cc=ref[S2]["ecc"],
                S2_eps_cu=ref[S2]["ecu"],
                model_report_sha256=sha(folder / REPORT),
                index_sha256=sha(folder / INDEX),
                zones_sha256=sha(f / "Wall_Boundary_Zones.json"),
                **digests,
            )
        )
    check(len(result) == 9 and sum(x["states"] for x in result) == 23972, "windows")
    return result


@lru_cache(None)
def curve(L, t, fco, fy):
    d = 22 if t > 100 else 25
    cfg = cage(L, t, d)
    B, H = cfg["hoop_width"], cfg["hoop_depth"]
    # B,H are actual outside hoop dimensions. The cover has already been removed.
    core = confined_concrete(B, H, 0, 16, 45, d, 2, 2, fco, 0.002, fy, 0.6)
    mat = rectangular_confinement_from_detailing(
        width_mm=B,
        depth_mm=H,
        cover_mm=0,
        hoop_diameter_mm=16,
        hoop_spacing_mm=45,
        longitudinal_bar_diameter_mm=d,
        bars_along_width=2,
        bars_along_depth=2,
        legs_x=2,
        legs_y=2,
        fco_mpa=fco,
        fyh_mpa=fy,
        eps_co=0.002,
        hoop_ultimate_strain=0.06,
        ecu_coefficients=(0.6,),
    )
    check(math.isclose(core["fcc"], mat["fcc_mpa"]), "matching Mander")
    as_mm = cfg["bars_each_end"] * rc.bar_area(d)
    ac = (B - 16) * (H - 16) * 2 * cfg["groups_per_leaf_end"] - as_mm
    plain = 0.2 * L * (600 - t) - as_mm - ac
    fcc = core["fcc"]
    ecc = core["ecc"]
    # ConcreteCM ascending envelope only, before the transition to the descending line.
    check(
        WEB["xcrn"] > 1 and END["xcrn"] > 1 and ecc > 0.0035 and core["ecu"] > 0.0035,
        "branch",
    )
    sigma = tsai_stress(0.002, fcc, ecc, EC * ecc / fcc, fcc / 5.2 - 1.9)
    web = tsai_stress(0.002, fco, 0.002, EC * 0.002 / fco, WEB["rc"])
    check(math.isclose(web, fco) and min(ac, plain) > 0, "area")
    bare = ((ac + plain) * web + as_mm * 400) / 1000
    restrained = (ac * sigma + plain * web + as_mm * 400) / 1000
    return {
        "length_mm": L,
        "plate_mm": t,
        "bar_mm": d,
        "hoop_width": B,
        "hoop_depth": H,
        "core_concrete_mm2": ac,
        "other_concrete_mm2": plain,
        "bar_area_mm2": as_mm,
        "core_pct": 100 * ac / (ac + plain),
        "fck_MPa": 50,
        "fco_MPa": fco,
        "hoop_MPa": fy,
        "Ec_MPa": EC,
        "ke": mat["ke"],
        "p_eff_MPa": mat["effective_lateral_pressure_mpa"],
        "rho_hoops": mat["rho_x"] + mat["rho_y"],
        "fcc_MPa": fcc,
        "eps_cc": ecc,
        "eps_cu": core["ecu"],
        "beyond_ecu": int(ecc > core["ecu"]),
        "beyond_006": int(ecc > 0.006),
        "beyond_020": int(ecc > 0.020),
        "web_at_002": web,
        "confined_at_002": sigma,
        "confined_at_0035": tsai_stress(
            0.0035, fcc, ecc, EC * ecc / fcc, fcc / 5.2 - 1.9
        ),
        "plain_end_kN": bare,
        "split_end_kN": restrained,
        "increment_kN": restrained - bare,
    }


def run():
    check(M50["fc_cylinder_mpa"] == 40 and M50["eps_c0"] == -0.002, "project grade")
    saved = archived()
    cards = []
    for j in range(25):
        for L in (2000, 4000, 6000):
            t = (PORTAL if L < 6000 else PLATE)[j]
            for fco, fy in OPTIONS:
                cards.append(
                    dict(
                        storey=j + 1,
                        axis="X" if L < 6000 else "Y",
                        **curve(L, t, fco, fy),
                    )
                )
    cases = []
    for info, time, a in snapshots():
        L, j = info["length_mm"], info["storey"] - 1
        sequence = PORTAL if info["pier"].startswith("X") else PLATE
        t = sequence[j]
        cap = cage(L, t, 22 if t > 100 else 25)["rc_end_kN"]
        g = 1.5 * sum(weight(L, j, False, sequence))
        n, m, v = 1.05 * a[:, 1] + g, 1.05 * a[:, 2], 1.05 * a[:, 0]
        force = edge(L, n, m)
        rcforce = edge(L, 1.05 * a[:, 13] + g, 1.05 * a[:, 14])
        steel = 0.2 * L * t * available(L, t, v, 335) / 1000
        code = force / (cap + steel)
        for fco, fy in OPTIONS:
            card = curve(L, t, fco, fy)
            plain = force / (card["plain_end_kN"] + steel)
            split = force / (card["split_end_kN"] + steel)
            i = int(split.argmax())
            cases.append(
                {
                    "job": info["job"],
                    "pier": info["pier"],
                    "storey": j + 1,
                    "cut": info["cut"],
                    "z_m": info["z_m"],
                    "fco": fco,
                    "fyh": fy,
                    "plate_mm": t,
                    "code_ref": code.max(),
                    "code_s": time[code.argmax()],
                    "plain_ref": plain.max(),
                    "split_ref": split.max(),
                    "time_s": time[i],
                    "end_kN": force[i],
                    "V_kN": v[i],
                    "N_kN": n[i],
                    "M_kNm": m[i],
                    "plate_kN": steel[i],
                    "plain_same": plain[i],
                    "old_split_rc": rcforce.max() / card["split_end_kN"],
                    "old_plain_rc": rcforce.max() / card["plain_end_kN"],
                }
            )
    check(len(cases) == 3375 * 4 and len(cards) == 300, "coverage")
    summary = []
    for scope in ("Overall", "S2", "S2 M2 X12"):
        for fco, fy in OPTIONS:
            items = [
                x
                for x in cases
                if x["fco"] == fco
                and x["fyh"] == fy
                and (
                    scope == "Overall"
                    or (scope == "S2" and x["storey"] == 2)
                    or (scope == "S2 M2 X12" and x["pier"] == S2 and "_M2_" in x["job"])
                )
            ]
            win = max(items, key=lambda x: x["split_ref"])
            check(
                items
                and (
                    scope != "Overall"
                    or math.isclose(
                        max(x["code_ref"] for x in items), 0.9812299856442, abs_tol=1e-8
                    )
                ),
                "portal reproduction",
            )
            summary.append(
                {
                    "scope": scope,
                    "cuts": len(items),
                    "fco_MPa": fco,
                    "fyh_MPa": fy,
                    "unaltered_ref": max(x["code_ref"] for x in items),
                    "plain_ref": max(x["plain_ref"] for x in items),
                    "split_ref": win["split_ref"],
                    "plain_same": win["plain_same"],
                    "job": win["job"],
                    "pier": win["pier"],
                    "z_m": win["z_m"],
                    "time_s": win["time_s"],
                    "N_kN": win["N_kN"],
                    "M_kNm": win["M_kNm"],
                    "V_kN": win["V_kN"],
                    "end_kN": win["end_kN"],
                    "plate_kN": win["plate_kN"],
                    "frozen_rc_plain": max(x["old_plain_rc"] for x in items),
                    "frozen_rc_split": max(x["old_split_rc"] for x in items),
                }
            )
    return {
        "ConfinedWall56": summary,
        "ConfinedWallCards56": cards,
        "ConfinedWallSaved56": saved,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    rows = run()
    if not args.verify:
        args.folder.mkdir(parents=True, exist_ok=True)
        check(
            not any((args.folder / (x + ".csv")).exists() for x in rows),
            "fresh files only",
        )
    for name, items in rows.items():
        fp = args.folder / (name + ".csv")
        if args.verify:
            with fp.open(encoding="utf-8-sig", newline="") as stream:
                for source, expected in zip(csv.DictReader(stream), items, strict=True):
                    check(source == {k: str(v) for k, v in expected.items()}, name)
        else:
            with fp.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(
                    stream, fieldnames=list(items[0]), lineterminator="\n"
                )
                writer.writeheader()
                writer.writerows(items)
        print(name, len(items), sha(fp))
