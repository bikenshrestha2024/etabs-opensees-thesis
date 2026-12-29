"""Square alternatives under original frozen Preview50 actions. No structural analysis.
[REF tools/preview50_sizing/README.md]
Run from checkout after extract and stations. All layout IDs and the single motion-free design basis stay separate.
"""

from sections import zones, rc, rp, dest, target, plane, sys
from functools import lru_cache

profiles = [
    ("S1150", 1150, 76, 4675),
    ("S1168", 1168, 76, 4675),
    ("S1175", 1175, 76, 4700),
]
sides = {1150: (28, 28, 28), 1168: (28, 25, 28), 1175: (25, 28, 25)}
robust = "--robust" in sys.argv
if robust:
    profiles = [("R1168", 1168, 76, 4675)]
    sides[1168] = (20, 20, 20)
prefix = "Robust" if robust else "Short"


@lru_cache(None)
def shape(h, n, m, edge, credit=True):
    bars = [(edge, n * rc.bar_area(40)), (h - edge, m * rc.bar_area(40))]
    if credit:
        bars += [(h * j / 4, 2 * rc.bar_area(dia)) for j, dia in enumerate(sides[h], 1)]
    return float(rc.moment_capacity(rc.interaction(h, h, bars, 45.0, 550.0), 0.0))


def limits(h, n, edge, V, T):
    d = h - edge
    rat = n * rc.bar_area(40) / (d * h)
    assert rc.beam_minimum_ratio(45, 550) <= rat <= 0.025
    assert (h - 152) / (n - 1) >= 80
    u = rc._beam_hoop_limits(
        V,
        T,
        width=h,
        depth=h,
        edge=edge - 20,
        tension=rc.Face(n, 40, 1),
        fck=45,
        fy=550,
        hinge=True,
        smallest_bar=40,
        tie_centre=48,
    )
    rate = 8 * rc.bar_area(16) / 75
    return u[0] / 4, u[2] / rate, u[3] * 4 / rate, 75 / u[4]


def evaluate(name, h, centre, clear):
    results = []
    for layout, beam in sorted({(l, b) for l, b, z in zones}):
        wall = target[beam]
        others = "END" if wall == "START" else "START"
        capacities = {}
        for z in ["START", "MIDDLE", "END"]:
            i = zones[layout, beam, z][0]
            top, bot = int(i["F_top"]), int(i["F_bottom"])
            offset = centre if z == others else 76
            if robust and z != wall:
                top = 7
                if z == others:
                    bot = 7
            capacities[z] = (
                shape(h, bot, top, offset),
                shape(h, top, bot, offset),
                top,
                bot,
                offset,
            )
        st, mi, en = [capacities[z] for z in ("START", "MIDDLE", "END")]
        opp = capacities[others][0]
        old = float(zones[layout, beam, others][0]["F_hog_R_kNm"])
        assert (robust and capacities[others][2:4] == (7, 7)) or (
            opp <= old and capacities[others][2:4] == (5, 5)
        )
        G, L, pg = [float(i[k]) for k in ("all_gravity_kN", "L_m", "pull_kN")]
        sway = 1.4 * max(st[0] + en[1], st[1] + en[0]) / (clear / 1000)
        main = []
        for l, r in [
            (float(i["left_m"]), float(i["right_m"])),
            (
                (2.35 if wall == "START" else clear / 1000 - 2.35),
                (2.35 if wall == "END" else clear / 1000 - 2.35),
            ),
        ]:
            clear_span = l + r
            main.append(
                (
                    (
                        (pg * l * r / clear_span + G * clear_span**2 / (4 * L))
                        / ((st[0] * r + en[0] * l) / clear_span + mi[1])
                        if pg
                        else None
                    ),
                    pg * max(l, r) / clear_span + G if pg else 0.0,
                )
            )
        low = [
            (shape(h, q[3], q[2], q[4], False), shape(h, q[2], q[3], q[4], False))
            for q in (st, mi, en)
        ]
        l, r = float(i["left_m"]), float(i["right_m"])
        apex_no_side = (
            (
                (pg * l * r / (l + r) + G * (l + r) ** 2 / (4 * L))
                / ((low[0][0] * r + low[2][0] * l) / (l + r) + low[1][1])
            )
            if pg
            else None
        )
        for z in ("START", "MIDDLE", "END"):
            hog, sag, n, m, offset = capacities[z]
            group = zones[layout, beam, z]

            def util(v):
                return max(float(v["hog_kNm"]) / hog, float(v["sag_kNm"]) / sag)

            peak = max(group, key=util)
            low_hog = shape(h, m, n, offset, False)
            low_sag = shape(h, n, m, offset, False)
            low_flex = max(
                max(float(v["hog_kNm"]) / low_hog, float(v["sag_kNm"]) / low_sag)
                for v in group
            )
            T = max(float(v["T_kNm"]) for v in group)
            direct = max(float(v["direct_kN"]) for v in group)
            Vcap = sway + float(peak["zone_gravity_kN"])
            runs = []
            for mech, bpull in main:
                V = 1.05 * max(direct, Vcap, bpull)
                stress, links, outer, spacing = map(
                    max, zip(*[limits(h, k, offset, V, T) for k in (n, m)])
                )
                mechanism = mech if z == "MIDDLE" else None
                runs.append(
                    dict(
                        V_kN=V,
                        stress=stress,
                        links=links,
                        outer=outer,
                        pitch=spacing,
                        mechanism=mechanism,
                        maximum=max(
                            stress, links, outer, spacing, util(peak), mechanism or 0.0
                        ),
                    )
                )
            info = dict(
                trial=name,
                layout=layout,
                beam=beam,
                zone=z,
                role="Wall" if z == wall else "Opposite" if z == others else "Middle",
                square_mm=h,
                side_bars_per_side_mm="/".join(map(str, sides[h])),
                clear_mm=clear,
                depth_use=h * 4 / clear,
                top=n,
                bottom=m,
                d_mm=h - offset,
                steel_pct_top=100 * n * rc.bar_area(40) / (h * (h - offset)),
                steel_pct_bottom=100 * m * rc.bar_area(40) / (h * (h - offset)),
                hog_R_kNm=hog,
                sag_R_kNm=sag,
                flexure_torsion=util(peak),
                critical=peak["case"],
                pull_kN=pg,
                T_kNm=T,
                V_direct_kN=direct,
                V_capacity_kN=Vcap,
                **runs[0],
                **{"seat_" + k: v for k, v in runs[1].items()},
                opposite_Mr_change_kNm=opp - old,
                release="HELD"
            )
            if robust:
                info.update(
                    hog_no_side_kNm=low_hog,
                    sag_no_side_kNm=low_sag,
                    flexure_no_side=low_flex,
                    mechanism_no_side=apex_no_side if z == "MIDDLE" else None,
                    maximum_no_side=max(
                        runs[0]["maximum"],
                        low_flex,
                        (apex_no_side or 0.0) if z == "MIDDLE" else 0.0,
                    ),
                )
            if z == wall:
                seat = plane(info, 650)
                V = runs[0]["V_kN"]
                info.update(
                    Mseat_kNm=seat,
                    wall_envelope_kNm=seat + 0.35 * V,
                    node_envelope_kNm=seat + 0.65 * V,
                    wall_couple_kN=(seat + 0.35 * V) * 1000 / (h - 152),
                    seat_couple_kN=seat * 1000 / (h - 152),
                    design_face_kN=0.87 * 550 * n * rc.bar_area(40) / 1e3,
                    enhanced_face_kN=1.25 * 550 * n * rc.bar_area(40) / 1e3,
                )
            results.append(info)
    return results


data = []
summary = []
for t in profiles:
    rows = evaluate(*t)
    assert len(rows) == 84
    data.extend(rows)
    for role in ("Wall", "Middle", "Opposite"):
        items = [v for v in rows if v["role"] == role]
        r = max(items, key=lambda v: v["maximum"])
        keys = [
            "flexure_torsion",
            "V_kN",
            "T_kNm",
            "stress",
            "links",
            "outer",
            "pitch",
            "mechanism",
            "maximum",
            "seat_stress",
            "seat_maximum",
            "seat_mechanism",
            "wall_couple_kN",
            "seat_couple_kN",
            "design_face_kN",
            "enhanced_face_kN",
        ]
        if robust:
            keys.extend(["flexure_no_side", "mechanism_no_side", "maximum_no_side"])
        summary.append(
            dict(
                trial=t[0],
                role=role,
                count=len(items),
                side_bars_per_side_mm=r["side_bars_per_side_mm"],
                over=sum(v["maximum"] > 1 for v in items),
                seat_over=sum(v["seat_maximum"] > 1 for v in items),
                layout=r["layout"],
                beam=r["beam"],
                zone=r["zone"],
                depth_use=r["depth_use"],
                d_mm=r["d_mm"],
                Mr_hog_kNm=r["hog_R_kNm"],
                Mr_sag_kNm=r["sag_R_kNm"],
                **{
                    k: max((v[k] for v in items if v.get(k) is not None), default=None)
                    for k in keys
                },
                release="HELD"
            )
        )
        print(t[0], role, *[round(summary[-1][k] or 0, 6) for k in keys])
if "--short-write" in sys.argv:
    rp.save(dest / (prefix + "Summary.csv"), summary)
    keys = list(dict.fromkeys(k for r in data for k in r))
    rp.save(dest / (prefix + "Checks.csv"), [{k: r.get(k) for k in keys} for r in data])
