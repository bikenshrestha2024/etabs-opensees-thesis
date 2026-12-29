"""Four wall receivers, frozen Preview50 forces, axial-free. All results remain held.
Run after extract.py, from repository root. [REF tools/preview50_sizing/README.md]
"""

from pathlib import Path
from collections import defaultdict
import os, sys, math, psutil, csv

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for key in [
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
]:
    os.environ[key] = "1"
sys.path.insert(0, str(Path.cwd()))
from components.nbc105 import rc_section_design as rc
from tools.preview50_sizing import replay as rp

if not __debug__:
    raise RuntimeError("Assertions required")
dest = Path(__file__).resolve().parent
target = {"287": "END", "295": "START", "321": "END", "331": "START"}
actions = rp.read(dest / "LocalActions.csv")
assert len(actions) == 2100
zones = defaultdict(list)
for a in actions:
    zones[a["layout"], a["beam"], a["zone"]].append(a)
assert len(zones) == 84 and all(len(v) == 25 for v in zones.values())


def cap(top, bot):
    # Rows contain counts and distances from the face. Interaction takes mm, square mm, MPa.
    layers = [(1250 - y, rc.bar_area(40) * n) for n, y in top] + [
        (y, rc.bar_area(40) * n) for n, y in bot
    ]
    layers.extend([(1250 * k / 4, 2 * rc.bar_area(20)) for k in range(1, 4)])
    return float(rc.moment_capacity(rc.interaction(1250, 1250, layers, 45, 550), 0.0))


def links(V, T, face, changed, width):
    # Mirror project hoop equations with area-weighted depth and actual outer bar spacing.
    bars = sum(n for n, y in face)
    d = 1250 - sum(n * y for n, y in face) / bars
    steel = rc.bar_area(40) * bars
    rho = steel / (1250 * d)
    assert rc.beam_minimum_ratio(45, 550) <= rho <= 0.025
    tau = (V + 1.6 * T / 1.25) * 1000 / (1250 * d)
    tc = rc.table_19(100 * rho, 45)
    d1 = 1250 - 2 * face[0][1]
    b1 = width if changed else 1128
    f = rc.STEEL_FACTOR * rc.STIRRUP_FY_LIMIT
    outer = T * 1e6 / (b1 * d1 * f) if tau > tc else 0.0
    rate = rc.bar_area(16) * 8 / 75
    needed = max(
        outer + V * 1e3 / (2.5 * d1 * f) if tau > tc else 0.0,
        (tau - tc) * 1250 / f,
        0.4 * 1250 / f,
    )
    # Conservative lateral pitch bound where the longitudinal bar group is narrower than the links.
    x1, y1 = (b1, 1250 - 2 * (face[0][1] - 28)) if changed else (1188, 1188)
    limit = max(75.0, min(d / 4, 8 * 40, 100.0))
    if T and tau > tc:
        limit = min(limit, x1, (x1 + y1) / 4)
    out = (tau / 4, needed / rate, outer * 4 / rate, 75 / limit)
    if not changed:
        u = rc._beam_hoop_limits(
            V,
            T,
            width=1250,
            depth=1250,
            edge=41,
            tension=rc.Face(bars, 40, 1),
            fck=45,
            fy=550,
            hinge=True,
            smallest_bar=40,
            tie_centre=31,
        )
        assert all(
            math.isclose(x, y)
            for x, y in zip(out, (u[0] / 4, u[2] / rate, u[3] * 4 / rate, 75 / u[4]))
        )
    return out


def trial(name, counts, pitch, width=326):
    table = []
    methods = []
    for layout, b in sorted({(l, b) for l, b, z in zones}):
        detail = {}
        for zone in ("START", "MIDDLE", "END"):
            row = zones[layout, b, zone][0]
            changed = bool(counts) and zone == target[b]
            top = (
                [(n, pitch[i]) for i, n in enumerate(counts)]
                if changed
                else [(int(row["F_top"]), 61)]
            )
            bot = top if changed else [(int(row["F_bottom"]), 61)]
            hog = cap(top, bot)
            sag = cap(bot, top)
            if not changed:
                assert math.isclose(hog, float(row["F_hog_R_kNm"])) and math.isclose(
                    sag, float(row["F_sag_R_kNm"])
                )
            detail[zone] = hog, sag, top, bot, changed
        st, mid, en = [detail[k] for k in ("START", "MIDDLE", "END")]
        sway = 1.4 * max(st[0] + en[1], st[1] + en[0]) / float(row["sway_m"])
        l, h, pg, L, G = [
            float(row[k])
            for k in ("left_m", "right_m", "pull_kN", "L_m", "all_gravity_kN")
        ]
        assert math.isclose(float(row["sway_m"]), 5.05)
        arm_sway = sway
        if name != "F":
            # Conditional 650 mm seat: rigid reaction reach measured from wall node
            # and effective opposite column face. Retain the worse original-span demand.
            arm_sway = sway * 5.05 / 4.70
        original = (
            (pg * l * h / (l + h) + G * (l + h) ** 2 / (4 * L))
            / ((st[0] * h + en[0] * l) / (l + h) + mid[1])
            if pg
            else None
        )
        newmech = (
            (pg * 2.35 / 2 + G * 4.7**2 / (4 * L)) / ((st[0] + en[0]) / 2 + mid[1])
            if pg and name != "F"
            else None
        )
        original_shear = pg * max(l, h) / (l + h) + G if pg else 0.0
        new_shear = pg / 2 + G if pg and name != "F" else 0.0
        mech = original
        imbalance = max(original_shear, new_shear)
        if newmech:
            mech = max(mech, newmech)
        for zone, (hog, sag, top, bot, changed) in detail.items():
            group = zones[layout, b, zone]

            def util(r):
                return max(float(r["hog_kNm"]) / hog, float(r["sag_kNm"]) / sag)

            peak = max(group, key=util)
            Vdirect = max(float(r["direct_kN"]) for r in group)
            Vcapacity = max(arm_sway, sway) + float(peak["zone_gravity_kN"])
            V = 1.05 * max(Vdirect, Vcapacity, imbalance)
            T = max(float(r["T_kNm"]) for r in group)
            tau, link, outer, spacing = map(
                max, zip(*[links(V, T, face, changed, width) for face in (top, bot)])
            )
            main = dict(trial=name, layout=layout, beam=b, zone=zone)
            for meth in sorted(set(x["method"] for x in group)):
                critical = max((x for x in group if x["method"] == meth), key=util)
                methods.append(
                    dict(
                        **main,
                        method=meth,
                        case=critical["case"],
                        flexure_torsion=util(critical)
                    )
                )
            table.append(
                dict(
                    **main,
                    revised=changed,
                    bars_top="+".join(str(n) for n, _ in top),
                    bars_bottom="+".join(str(n) for n, _ in bot),
                    bar_centres_mm="/".join(str(y) for _, y in top),
                    d_mm=1250 - sum(n * y for n, y in top) / sum(n for n, y in top),
                    b1_mm=width if changed else 1128,
                    hog_R_kNm=hog,
                    sag_R_kNm=sag,
                    flexure_torsion=util(peak),
                    critical=peak["case"],
                    pull_kN=pg,
                    original_mechanism=original if zone == "MIDDLE" else None,
                    seat_mechanism=newmech if zone == "MIDDLE" else None,
                    capacity_original_kN=sway + float(peak["zone_gravity_kN"]),
                    capacity_seat_kN=arm_sway + float(peak["zone_gravity_kN"]),
                    apex_mechanism=mech if zone == "MIDDLE" else None,
                    direct_kN=Vdirect,
                    capacity_shear_kN=Vcapacity,
                    imbalance_shear_kN=imbalance,
                    V_kN=V,
                    T_kNm=T,
                    stress=tau,
                    links=link,
                    outer=outer,
                    spacing=spacing,
                    max_use=max(
                        util(peak),
                        tau,
                        link,
                        outer,
                        spacing,
                        mech if zone == "MIDDLE" and mech else 0.0,
                    ),
                    release="HELD"
                )
            )
    return table, methods


profiles = [
    ("F", [], []),
    ("N100", [4, 4, 2], [76, 176, 276]),
    ("N80", [4, 4, 2], [76, 156, 236]),
    ("N85", [4, 4, 2], [76, 161, 246]),
    ("Collector80", [4, 4, 2], [76, 156, 236], 1098),
    ("Collector9", [9], [76], 1098),
    ("Collector12", [4, 4, 4], [76, 156, 236], 1098),
]
allrows = []
allmethods = []
summary = []
for name, *settings in profiles:
    batch, meth = trial(name, *settings)
    allrows.extend(batch)
    allmethods.extend(meth)
    for where in ("Changed end", "Middle", "Opposite end"):
        z = [
            r
            for r in batch
            if (
                "Changed end"
                if r["zone"] == target[r["beam"]]
                else "Middle" if r["zone"] == "MIDDLE" else "Opposite end"
            )
            == where
        ]
        peak = max(z, key=lambda v: v["max_use"])
        results = {
            k: max((v[k] for v in z if v[k] is not None), default=None)
            for k in (
                "flexure_torsion",
                "apex_mechanism",
                "stress",
                "links",
                "outer",
                "spacing",
                "max_use",
            )
        }
        summary.append(
            dict(
                trial=name,
                zone=where,
                count=len(z),
                over=sum(r["max_use"] > 1 for r in z),
                d_mm=peak["d_mm"],
                hog_R_kNm=peak["hog_R_kNm"],
                sag_R_kNm=peak["sag_R_kNm"],
                **results,
                layout=peak["layout"],
                beam=peak["beam"],
                end=peak["zone"],
                release="HELD"
            )
        )

# Signed equivalent moment envelope divided by face group spacing is a force-couple
# estimate, not an extracted fibre stress. Full tensile development governs the
# transfer sensitivity. No assumed weld, stud, anchorage or wall resistance.
transfer = []
station = rp.read(dest / "StationActions.csv")
assert len(station) == 2100
supports = {
    v["node"]: v for v in rp.read(dest.parents[1] / "Study36/Supports/Nodes.csv")
}
for v in station:
    n = supports[v["wall_node"]]
    assert n["receiver"] == "L_WALL" and not n["column_below"] and not n["column_above"]
    assert (
        v["beam"] in n["beams"].split()
        and v["zone"] == target[v["beam"]]
        and float(v["wall_half_m"]) == 0
    )


def plane(r, mm):
    chosen = [
        s
        for s in station
        if s["layout"] == r["layout"]
        and s["beam"] == r["beam"]
        and int(s["offset_mm"]) == mm
    ]
    assert len(chosen) == 25
    return max(max(float(g["hog_kNm"]), float(g["sag_kNm"])) for g in chosen)


for r in allrows:
    if not r["revised"]:
        continue
    group = zones[r["layout"], r["beam"], r["zone"]]
    n = sum(map(int, r["bars_top"].split("+")))
    steel = n * rc.bar_area(40)
    d = r["d_mm"]
    lever = 2 * d - 1250.0
    hog = max(float(v["hog_kNm"]) for v in group)
    sag = max(float(v["sag_kNm"]) for v in group)
    assert min(lever, d) > 0 and r["hog_R_kNm"] == r["sag_R_kNm"]
    node, wall, seat = [plane(r, k) for k in (0, 300, 650)]
    transfer.append(
        dict(
            node_kNm=node,
            wall_face_kNm=wall,
            collector_kNm=seat,
            SCWB_here="N/A wall node",
            trial=r["trial"],
            layout=r["layout"],
            beam=r["beam"],
            zone=r["zone"],
            n_face=n,
            steel_mm2=steel,
            d_mm=d,
            steel_ratio=steel / (1250 * d),
            minimum_ratio=rc.beam_minimum_ratio(45, 550),
            maximum_screen=0.025,
            lever_mm=lever,
            hog_equiv_kNm=hog,
            sag_equiv_kNm=sag,
            face_couple_kN=max(hog, sag) * 1000 / lever,
            Mr_equiv_couple_kN=r["hog_R_kNm"] * 1000 / lever,
            design_per_bar_kN=0.87 * 550 * rc.bar_area(40) / 1000,
            design_yield_face_kN=0.87 * 550 * steel / 1000,
            nominal_yield_face_kN=550 * steel / 1000,
            enhanced_per_bar_kN=1.25 * 550 * rc.bar_area(40) / 1000,
            enhanced_face_kN=1.25 * 550 * steel / 1000,
            design_bond_tension_mm=0.87 * 550 * 40 / (4 * 1.9 * 1.6),
            enhanced_bond_tension_mm=1.25 * 550 * 40 / (4 * 1.9 * 1.6),
            tail_12db_mm=480,
            V_envelope_kN=r["V_kN"],
            T_envelope_kNm=r["T_kNm"],
            offset_face_yield_screen=(seat + 0.350 * r["V_kN"])
            * 1e6
            / (lever * 0.87 * 550 * steel),
            offset_mm=350,
            offset_additional_M_kNm=0.350 * r["V_kN"],
            offset_envelope_kNm=seat + 0.350 * r["V_kN"],
            collector_couple_kN=seat * 1000 / lever,
            collector_flexure=seat / r["hog_R_kNm"],
            upper_to_node_kNm=seat + 0.650 * r["V_kN"],
            offset_face_couple_kN=(seat + 0.350 * r["V_kN"]) * 1000 / lever,
            offset_flexure_screen=(seat + 0.350 * r["V_kN"]) / r["hog_R_kNm"],
            release="HELD",
        )
    )
candidates = []
for name in dict.fromkeys(r["trial"] for r in transfer):
    en = [r for r in transfer if r["trial"] == name]
    zones_for = [r for r in allrows if r["trial"] == name]
    wall = [r for r in zones_for if r["revised"]]
    other = [r for r in zones_for if not r["revised"] and r["zone"] != "MIDDLE"]
    keys = (
        "node_kNm",
        "wall_face_kNm",
        "collector_kNm",
        "collector_couple_kN",
        "offset_envelope_kNm",
        "offset_face_couple_kN",
        "offset_face_yield_screen",
        "upper_to_node_kNm",
        "design_yield_face_kN",
        "enhanced_face_kN",
    )
    assert len(en) == len(wall) == len(other) == 28
    candidates.append(
        dict(
            trial=name,
            bars=wall[0]["bars_top"],
            centres=wall[0]["bar_centres_mm"],
            d_mm=wall[0]["d_mm"],
            b1_mm=wall[0]["b1_mm"],
            steel_pct=100 * en[0]["steel_ratio"],
            Mr_kNm=wall[0]["hog_R_kNm"],
            **{
                k: max(v[k] for v in wall)
                for k in (
                    "flexure_torsion",
                    "stress",
                    "links",
                    "outer",
                    "spacing",
                    "V_kN",
                    "T_kNm",
                )
            },
            apex=max(v["apex_mechanism"] or 0 for v in zones_for),
            apex_seat=max(v["seat_mechanism"] or 0 for v in zones_for),
            opposite=max(v["max_use"] for v in other),
            whole_beam=max(v["max_use"] for v in zones_for),
            **{k: max(r[k] for r in en) for k in keys},
            release="HELD"
        )
    )
if "--write" in sys.argv:
    rp.save(dest / "Candidates.csv", candidates)
    assert len(transfer) == 168 and len(allrows) == 588 and len(allmethods) == 2940
    rp.save(dest / "Transfer.csv", transfer)
    for file, rows in [
        ("ZoneChecks", allrows),
        ("MethodFlexure", allmethods),
        ("Summary", summary),
    ]:
        rp.save(dest / (file + ".csv"), rows)
