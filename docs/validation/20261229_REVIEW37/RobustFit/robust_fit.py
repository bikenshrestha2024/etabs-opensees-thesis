"""Storey 13 layout sensitivity. [REF tools/preview50_sizing/README.md]
Run with -B robust_fit.py ../outputs NEW_FOLDER. Offline. All clearances mm.
"""

from pathlib import Path
import csv, hashlib, gzip, json, math, sys

root, dest = map(Path, sys.argv[1:])
s = root / "Study33"


def read(f):
    with f.open(encoding="utf-8-sig") as h:
        return list(csv.DictReader(h))


def put(name, rows):
    with (dest / (name + ".csv")).open("x", encoding="utf-8-sig", newline="") as h:
        w = csv.DictWriter(h, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def verified(file, sha):
    blob = file.read_bytes()
    if hashlib.sha256(blob).hexdigest() != sha:
        raise ValueError(file.name)
    return json.loads(gzip.decompress(blob))


def check(x):
    if not x:
        raise ValueError("Unexpected source geometry or identity")


cases = [
    (1308, "287", "END", "379", "END", 6, 6, 1, 1),
    (1309, "295", "START", "395", "END", 6, 12, 1, -1),
    (1333, "321", "END", "387", "START", 18, 6, -1, 1),
    (1334, "331", "START", "403", "START", 18, 12, -1, -1),
]
sources = read(root / "Study36/Supports/Sources.csv")
check(
    [r["layout"] for r in sources] == ["M" + str(i) for i in range(7)]
    and len({i["mapping_sha256"] for i in sources}) == 1
)
returns = []
exteriors = []
bar_map = {}
for row in sources:
    layout = row["layout"]
    fr = verified(s / "Cages" / layout / "FrameSections.json.gz", row["frame_sha256"])
    row["cage17_sha256"] = next(
        v["cage17_sha256"]
        for v in read(s / "Cages/Summary.csv")
        if v["layout"] == layout
    )
    raw = verified(
        root / "Cage17" / layout / "CandidateSections.json.gz", row["cage17_sha256"]
    )
    check(raw["cover_mm"]["WALL"] == 40 and raw["cover_mm"]["BEAM"] == 25)
    with (s / "TrialF/Cases" / layout / "OpenSees_Complete_Model_Data_V118.json").open(
        "rb"
    ) as f:
        head = f.read(10 * 2**20)
        h = hashlib.sha256(head)
        for chunk in iter(lambda: f.read(524288), b""):
            h.update(chunk)
    check(h.hexdigest() == row["model_sha256"])
    data = json.loads(head.partition(b'  "gravity":')[0] + b'"gravity":{}}')
    for n, b, z, c, cz, x, y, sx, sy in cases:
        check(data["nodes"][str(n)] == [x, y, 51.8])
        for member, end, count, d in ((b, z, 9, 61), (c, cz, 5, 126)):
            (v,) = [v for v in fr["beams"] if v["beam"] == member and v["zone"] == end]
            (seg,) = v["segments"]
            e = data["frames"][seg]
            check(
                e["object"] == member
                and e["nodes"][int(end == "END")] == n
                and e["length"] == 1.5
            )
            check(
                v["width_mm"] == v["depth_mm"] == 1250
                and v["top"] == v["bottom"] == [count, 40, 1]
            )
            check(
                v["hoops"] == dict(hoop_mm=16, legs=8, spacing_mm=75)
                and v["side"] == [3, 20]
            )
            bars = fr["beam_bar_centres_mm"][member + "_" + end]
            check(
                sorted(bars)
                == sorted(
                    [
                        [u, sg * (625 - d), 40]
                        for u in range(-564, 565, 1128 // (count - 1))
                        for sg in (-1, 1)
                    ]
                    + [[u, zs, 20] for u in (-574, 574) for zs in (-312.5, 0, 312.5)]
                )
            )
        (middle,) = [v for v in fr["beams"] if v["beam"] == b and v["zone"] == "MIDDLE"]
        check(middle["top"] == [5, 40, 1] and middle["bottom"] == [13, 40, 1])
        cells = {}
        for wall in data["shells"]:
            if n not in wall["nodes"] or wall["category"] != "SHEAR WALL":
                continue
            p = wall["properties"]
            check(p["thickness"] == 0.6 and p["steel_plate_m"] == 0.036)
            xx, yy, zz = zip(*(data["nodes"][str(k)] for k in wall["nodes"]))
            axis = "X" if max(xx) > min(xx) else "Y"
            check(
                max(round((a - x) * sx * 1000) for a in xx)
                == (400 if axis == "X" else 0)
            )
            check(
                max(round((a - y) * sy * 1000) for a in yy)
                == (1200 if axis == "Y" else 0)
            )
            side = "above" if min(zz) == 51.8 else "below"
            cells[axis + side] = wall["object"]
            stack = (
                (f"X{y}_X6-8" if x == 6 else f"X{y}_X16-18")
                if axis == "X"
                else f"Y{x}_X6-12"
            )
            (w,) = [
                w
                for w in raw["walls"]
                if w["stack"] == stack
                and abs(w["z_m"] - (51.8 if side == "above" else 48)) < 1e-6
            ]
            check(w["web_bars"] == [16, 150] and w["horizontal_bars"] == [20, 125])
            if axis == "Y":
                check(
                    w["end_bars"] == [12, 25]
                    and w["end_hoops"]["hoop_mm"] == 12
                    and w["end_hoops"]["spacing_mm"] == 100
                    and w["end_zone_mm"] == 1200
                )
            else:
                check(
                    w["end_bars"] is None
                    and w["end_hoops"] is None
                    and w["length_mm"] == 2000
                )
        check(len(cells) == 4)
        returns.append(
            dict(
                layout=layout,
                node=n,
                Y=b,
                end=z,
                X=c,
                X_end=cz,
                x_m=x,
                y_m=y,
                z_m=51.8,
                u_sign=sx,
                v_sign=sy,
                X_return_to_x_m=x + 2 * sx,
                Y_wall_to_y_m=y + 6 * sy,
                X_plate_y_min_m=y - 0.0275,
                X_plate_y_max_m=y + 0.0275,
                Y_plate_x_min_m=x - 0.0275,
                Y_plate_x_max_m=x + 0.0275,
                wall_half_mm=300,
                TrialF_mm=36,
                overlay_mm=55,
                **cells,
            )
        )
        far = "END" if z == "START" else "START"
        (farrow,) = [q for q in fr["beams"] if q["beam"] == b and q["zone"] == far]
        check(
            farrow["top"] == farrow["bottom"] == [5, 40, 1]
            and farrow["span_m"] == 6
            and farrow["clear_m"] == 5.35
        )
        farseg = data["frames"][farrow["segments"][0]]
        far_node = farseg["nodes"][int(far == "END")]
        check(data["nodes"][str(far_node)] == [x, y - 6 * sy, 51.8])
        segs = [
            j for j in data["frames"] if j["category"] == "BEAM" and j["object"] == b
        ]
        check(len(segs) == 4 and all(j["length"] == 1.5 for j in segs))
        apex = segs[1]["nodes"][1]
        check(data["nodes"][str(apex)] == [x, y - 3 * sy, 51.8])
        anchors = [
            j["object"]
            for j in data["frames"]
            if apex in j["nodes"] and j["category"] == "BRACE"
        ]
        columns = {}
        cross = []
        for q in data["frames"]:
            if far_node not in q["nodes"]:
                continue
            qid = q["object"]
            if q["category"] == "COLUMN":
                (k,) = [k for k in fr["columns"] if k["column"] == qid]
                check(k["size_mm"] == 1300 and k["hoops"]["hoop_mm"] == 12)
                columns[k["storey"]] = k
            elif q["category"] == "BEAM" and qid != b:
                xxzone = "START" if q["nodes"][0] == far_node else "END"
                xbars = fr["beam_bar_centres_mm"][qid + "_" + xxzone]
                check(
                    sorted(xbars)
                    == sorted(
                        [
                            [u, sign * 499, 40]
                            for u in (-564, -282, 0, 282, 564)
                            for sign in (-1, 1)
                        ]
                        + [
                            [u, zs, 20]
                            for u in (-574, 574)
                            for zs in (-312.5, 0, 312.5)
                        ]
                    )
                )
                cross.append(qid)
        check(
            len(cross) == 2 and columns[13]["bars"] == 28 and columns[14]["bars"] == 20
        )
        cl = sorted(
            set(
                tuple(i)
                for col in columns.values()
                for i in col["section_bar_centres_mm"]
            )
        )
        check(
            len(cl) == 28
            and all(r == 36 for u, v, r in cl)
            and cl == bar_map.setdefault(b, cl)
        )
        exteriors.append(
            dict(
                layout=layout,
                beam=b,
                wall_node=n,
                opposite=far,
                opposite_node=far_node,
                x_mm=x * 1000,
                y_mm=(y - 6 * sy) * 1000,
                c_below=columns[13]["column"],
                c_above=columns[14]["column"],
                below_bars=28,
                above_bars=20,
                far_X=" ".join(cross),
                apex=apex,
                raw_steel_at_apex=" ".join(anchors),
                status="HELD",
            )
        )
    print(layout, "verified", flush=True)


def rounded(x):
    return round(x, 3)


def gap(signal, support, station):
    # Longitudinal Y beam extends inward from its stop. X bars span joint.
    u, z, d = signal
    v, w, r = support
    return math.hypot(max(0, station - v), z - w) - (d + r) / 2


def cg(signal, station):
    u, z, d = signal
    return min(
        math.hypot(u - a, max(0, station - q)) - (d + r) / 2 for a, q, r in bar_map[b]
    )


def xrow(h, edge=126):
    return [
        (u, z, d)
        for u in (-h / 2 + 61, -h / 4 + 30.5, 0, h / 4 - 30.5, h / 2 - 61)
        for z in [h / 2 - edge, -h / 2 + edge]
        for d in [40]
    ] + [(u, z, 20) for u in (-h / 2 + 51, h / 2 - 51) for z in (-h / 4, 0, h / 4)]


def xclear(sig, xrows, station, off=0):
    u, z, d = sig
    return min(gap((u, z + off, d), p, station) for p in xrows)


def mingap(sig, others):
    u, z, d = sig
    return min(
        math.hypot(u - v, z - w) - (r + d) / 2 for v, w, r in others if sig != (v, w, r)
    )


shared = []
legs = []
stations = []
main = []
checks = []
sens = []
route = []
hardware = []
for n, b, z, c, cz, x, y, sx, sy in cases:
    far = next(row["opposite_node"] for row in exteriors if row["beam"] == b)
    for name, h, opp, clear in [("R1168", 1168, 76, 4675)]:
        a = 650
        f = 6000 - a - clear
        base = dict(
            profile=name,
            layout="M0-M6",
            beam=b,
            wall_end=z,
            wall_node=n,
            exterior_node=far,
        )
        width = h / 2 - 76
        pitch = width / 6

        def row(cnt, edge, sign):
            idx = {
                7: [-6, -3, -1, 0, 1, 3, 6],
                9: [-6, -4, -3, -1, 0, 1, 3, 4, 6],
                13: list(range(-6, 7)),
            }[cnt]
            return [(pitch * j, sign * (h / 2 - edge), 40) for j in idx]

        side = [(u, k * h / 4, 20) for u in [-518, 518] for k in (-1, 0, 1)]

        def cage(nt, nb, edge):
            return row(nt, edge, 1) + row(nb, edge, -1) + side

        ends = [cage(9, 9, 76), cage(7, 13, 76), cage(7, 7, opp)]

        def code(sig):
            u, zz, d = sig
            return f"{b}-" + (
                f"S{int(u):+d}_{int(zz):+d}"
                if d == 20
                else ("T" if zz > 0 else "B") + f"{round(u/pitch):+d}"
            )

        inter = set.intersection(*map(set, ends))
        check(
            len(inter) == 20
            and all(
                sum(d == 40 and zz * sg > 0 for u, zz, d in inter) == 7
                for sg in (-1, 1)
            )
        )
        for sig in sorted(inter):
            u, zz, d = sig
            shared.append(
                dict(
                    **base,
                    path=code(sig),
                    dia=d,
                    u_mm=rounded(u),
                    z_mm=zz,
                    x_mm=rounded(x * 1000 + sx * u),
                    wall_y_mm=y * 1000 - sy * a,
                    far_y_mm=y * 1000 + sy * (-6000 + f),
                    face_distance_mm=clear,
                    status="UNDEVELOPED",
                )
            )
        lines = sorted(
            sign * (pitch * j + 28) for j in [0, 1, 3, 6] for sign in [-1, 1]
        )
        for j, line in enumerate(lines):
            sep = [
                (abs(line - q[0]) - 8 - q[2] / 2, code(q))
                for q in set.union(*map(set, ends))
            ]
            check(min(sep)[0] >= -1e-7)
            tangent = sorted(key for gap_, key in sep if abs(gap_) < 1e-7)
            check(len(tangent) >= 2)
            legs.append(
                dict(
                    **base,
                    leg=j + 1,
                    u_mm=rounded(line),
                    global_x_mm=rounded(x * 1000 + sx * line),
                    diameter_mm=16,
                    tangent_paths=" ".join(tangent),
                    next_axis_mm=rounded(lines[j + 1] - line) if j < 7 else "",
                    min_other_bar_gap_mm=rounded(min(dx for dx, _ in sep if dx > 1e-7)),
                    status="HOOK AND BEND HELD",
                )
            )
        ss = list(range(50, clear, 75))
        check(len(ss) == 62 and clear - ss[-1] == 50)
        for i, ds in enumerate(ss):
            v = -a - ds
            stations.append(
                dict(
                    **base,
                    station=i + 1,
                    from_wall_plane_mm=ds,
                    from_far_plane_mm=clear - ds,
                    v_mm=v,
                    global_y_mm=y * 1000 + sy * v,
                    offset_from_apex_mm=v + 3000,
                    status="HARDWARE HELD",
                )
            )
        for idz, (region, pos) in enumerate(zip(("WALL", "MIDDLE", "EXTERIOR"), ends)):
            stop = (a, 3000, f)[idz]
            v = (-a, -3000, -6000 + f)[idz]
            for idx, item in enumerate(pos, 1):
                u, zz, d = item
                main.append(
                    dict(
                        **base,
                        zone=region,
                        path=code(item),
                        shared_all=int(item in inter),
                        X_plate_if_extended=int(idz == 0 and u > -d / 2),
                        Y_plate_if_extended=int(idz == 0 and abs(u) < 27.5 + d / 2),
                        bar_id=f"{b}-{region}-{idx:02}",
                        face=("SIDE" if d == 20 else "TOP" if zz > 0 else "BOTTOM"),
                        dia=d,
                        u_mm=rounded(u),
                        v_mm=v,
                        relative_z_mm=zz,
                        x_mm=rounded(x * 1000 + sx * u),
                        y_mm=y * 1000 + sy * v,
                        depth_from_top_mm=h / 2 - zz,
                        edge_less_radius_and_link_mm=rounded(
                            h / 2 - max(abs(u), abs(zz)) - d / 2 - 16
                        ),
                        min_neighbour_mm=rounded(mingap(item, pos)),
                        X_gap_current_mm=(
                            "" if idz == 1 else rounded(xclear(item, xrow(1250), stop))
                        ),
                        column_gap_mm=rounded(cg(item, f)) if idz == 2 else "",
                        column_through_mm=rounded(cg(item, -650)) if idz == 2 else "",
                        X_through_mm=(
                            rounded(xclear(item, xrow(1250), -650)) if idz == 2 else ""
                        ),
                        status="HELD",
                    )
                )
                if idz != 1:
                    edge = h / 2 - max(abs(u), abs(zz))
                    hardware.append(
                        dict(
                            **base,
                            zone=region,
                            path=code(item),
                            id=idx,
                            dia=d,
                            max_OD_adjacent_zero_gap_mm=rounded(
                                min(
                                    math.hypot(u - uu, zz - z2)
                                    for uu, z2, d2 in pos
                                    if (uu, z2, d2) != item
                                )
                            ),
                            max_OD_40_cover_mm=rounded(2 * (edge - 40)),
                            max_OD_40_cover_and_link_mm=rounded(2 * (edge - 40 - 16)),
                            status="NO SPECIFIED HARDWARE",
                        )
                    )
        r = ends[2]
        r0 = ends[0]

        def low(ba, xh, stop, offset=0):
            return rounded(min(xclear(q, xrow(xh), stop, offset) for q in ba))

        checks.append(
            dict(
                **base,
                B_D_mm=h,
                opp_depth_mm=opp,
                wall_face_mm=a,
                column_face_mm=f,
                clear_mm=clear,
                max_D_mm=clear / 4,
                additional_projection_budget_mm=clear - 4 * h,
                wall_end_zone_mm=1500 - a,
                column_end_zone_mm=1500 - f,
                wall_X_envelope_gap_mm=a - 625,
                far_X_envelope_gap_mm=f - 625,
                wall_X_bar_clear_mm=low(r0, 1250, a),
                far_X_bar_clear_mm=low(r, 1250, f),
                column_clear_mm=rounded(min(cg(q, f) for q in r)),
                far_column_through_clashes=sum(cg(q, -650) < 0 for q in r),
                far_X_through_clashes=sum(xclear(q, xrow(1250), -650) < 0 for q in r),
                wall_X_plate_if_extended=sum(u > -d / 2 for u, zz, d in r0),
                wall_Y_plate_if_extended=sum(abs(u) < 27.5 + d / 2 for u, zz, d in r0),
                min_Y_cage_gap_mm=rounded(
                    min(mingap(q, ba) for ba in ends for q in ba)
                ),
                through_jog_mm=opp - 76,
                link_centroid_from_edge_mm=48,
                shared_positions_per_face=7,
                status="HELD",
            )
        )
        for xh in [1250, 1175, 1150]:
            for bias, off in [("CENTRED", 0), ("TOP FLUSH", (xh - h) / 2)]:
                xr = xrow(xh)
                sens.append(
                    dict(
                        **base,
                        X_square_mm=xh,
                        X_alignment=bias,
                        Y_z_offset=off,
                        wall_X_clear_mm=low(r0, xh, a, off),
                        far_X_clear_mm=low(r, xh, f, off),
                        far_through_X_clear_mm=low(r, xh, -650, off),
                        column_through_clear_mm=rounded(min(cg(q, -650) for q in r)),
                        X_bar_edge_mm=126,
                        wall_envelope_gap_mm=a - xh / 2,
                        far_envelope_gap_mm=f - xh / 2,
                        status="HELD",
                    )
                )
        for j in range(-6, 7):
            route.append(
                dict(
                    **base,
                    grid_index=j,
                    u_mm=rounded(j * pitch),
                    at_wall_top_bottom=int(abs(j) in [0, 1, 3, 4, 6]),
                    at_middle_top=int(abs(j) in [0, 1, 3, 6]),
                    at_middle_bottom=1,
                    at_opposite_top_bottom=int(abs(j) in [0, 1, 3, 6]),
                    opposite_depth_change_mm=opp - 76 if abs(j) in [0, 1, 3, 6] else "",
                    status="DEVELOPMENT HELD",
                )
            )
check(
    len(checks) == 4
    and len(exteriors) == 28
    and len(main) == 280
    and len(shared) == 80
    and len(legs) == 32
    and len(stations) == 248
)
check(
    all(
        r["additional_projection_budget_mm"] >= 0
        and r["min_Y_cage_gap_mm"] >= 40
        and r["far_column_through_clashes"]
        and r["far_X_through_clashes"]
        for r in checks
    )
)
dest.mkdir(parents=True, exist_ok=False)
for file, rows in [
    ("Sources", sources),
    ("Returns", returns),
    ("Exterior", exteriors),
    ("Dimensions", checks),
    ("Bars", main),
    ("Sensitivity", sens),
    ("Transition", route),
    ("Hardware", hardware),
    ("Shared", shared),
    ("Legs", legs),
    ("Stations", stations),
]:
    put(file, rows)
    print(file, len(rows))
