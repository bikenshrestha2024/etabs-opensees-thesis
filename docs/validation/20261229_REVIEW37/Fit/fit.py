"""Storey 13 layout sensitivity. [REF tools/preview50_sizing/README.md]
Run with -B fit.py ../outputs NEW_FOLDER. Offline. All clearances mm.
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
    print(layout, "verified", flush=True)

short = [-163, -83, 83, 163]
pair = [-83, 83]
long = [-200, -100, 100, 200]
plans = [
    ("Collector80", [76, 156, 236], [[-549, -83, 83, 549], short, pair], 126, -650),
    ("Collector85", [76, 161, 246], [[-549, -83, 83, 549], short, pair], 126, -650),
    ("N80", [76, 156, 236], [short, short, pair], 126, -650),
    ("Original", [61], [list(range(-564, 565, 141))], 126, 1200),
    ("A100", [76, 176, 276], [long, long, [-100, 100]], 126, 1200),
    ("B100", [76, 176, 276], [short, short, pair], 126, 1200),
    ("X301", [76, 156, 236], [short, short, pair], 301, 1200),
    ("X311", [76, 161, 246], [short, short, pair], 311, 1200),
    ("X141", [76, 206, 286], [short, short, pair], 141, 1200),
    ("Offset10", [76, 206, 286, 366, 446], [[-163, -83]] * 5, 141, 1200),
]
detail = []
results = []
ties = []
sidebars = []
for n, b, z, c, cz, x, y, sx, sy in cases:
    for label, depths, offsets, xd, stop in plans:
        collector = stop < 0
        common = dict(plan=label, node=n, Y_beam=b, end=z, X_beam=c, layouts="M0-M6")
        coords = [
            (i, d, u) for i, (d, us) in enumerate(zip(depths, offsets), 1) for u in us
        ]
        collected = []
        for face, sgn in (("TOP", 1), ("BOTTOM", -1)):
            for j, (k, d, u) in enumerate(coords, 1):
                # Intrusion if a projected bar cylinder intersects an unrelieved plate.
                px = math.hypot(max(-u, 0, u - 2000), max(-27.5 - stop, 0)) - 20
                py = math.hypot(max(abs(u) - 27.5, 0), max(-stop, 0)) - 20
                gap_x = math.hypot(max(u, 0), max(-564 - stop, 0), d - xd) - 40
                gap_xside = math.hypot(max(u, 0), max(-574 - stop, 0), d - 312.5) - 30
                side_offset = 574 if label == "Original" else 559
                gap_ys = math.hypot(abs(u) - side_offset, d - 312.5) - 30
                gap_yy = min(
                    math.hypot(u - u2, d - d2) - 40
                    for i2, d2, u2 in coords
                    if (u, d) != (u2, d2)
                )
                edge = min(d, 625 - abs(u))
                collected.append(
                    dict(
                        **common,
                        face=face,
                        bar_id=f"{b}-{face[0]}{j:02}",
                        layer=k,
                        diameter=40,
                        u_mm=u,
                        v_end_mm=stop,
                        depth_from_face_mm=d,
                        z_relative_centre_mm=sgn * (625 - d),
                        global_x_mm=x * 1000 + sx * u,
                        global_y_end_mm=y * 1000 + sy * stop,
                        X_plate_hit=int(px < 0),
                        Y_plate_hit=int(py < 0),
                        X_plate_gap_mm=round(px, 2),
                        Y_plate_gap_mm=round(py, 2),
                        wall_side_hoop_gap_mm="" if collector else 248 - abs(u) - 20,
                        wall_boundary_gap_mm="" if collector else 223 - abs(u) - 20,
                        Y_side_bar_gap_mm=round(gap_ys, 3),
                        Y_main_gap_mm=round(gap_yy, 3),
                        X_main_gap_mm=round(gap_x, 3),
                        X_side_bar_gap_mm=round(gap_xside, 3),
                        edge_minus_bar_and_link_mm=edge - 20 - 16,
                        head_OD_edge_only_mm=2 * (edge - 40) if collector else "",
                        status="HELD",
                    )
                )
        detail.extend(collected)
        if collector:
            for u in [-559, 559]:
                for zz in [-312.5, 0, 312.5]:
                    sidebars.append(
                        dict(
                            **common,
                            diameter=20,
                            u_mm=u,
                            v_end_mm=stop,
                            z_relative_centre_mm=zz,
                            global_x_mm=x * 1000 + sx * u,
                            global_y_end_mm=y * 1000 + sy * stop,
                            min_main_gap_mm=round(
                                min(
                                    math.hypot(
                                        u - i["u_mm"], zz - i["z_relative_centre_mm"]
                                    )
                                    - 30
                                    for i in collected
                                ),
                                3,
                            ),
                            edge_minus_bar_and_link_mm=625 - abs(u) - 10 - 16,
                            status="HELD",
                        )
                    )

        def mn(field):
            return min(r[field] for r in collected)

        results.append(
            dict(
                **common,
                route="face transfer" if collector else "straight projection",
                v_end_mm=stop,
                face_layers="+".join(map(lambda v: str(len(v)), offsets)),
                depths_mm="/".join(map(str, depths)),
                face_centroid_mm=sum(v[1] for v in coords) / len(coords),
                X_row_depth_mm=xd,
                X_own_side_clear_mm=round(math.hypot(10, 312.5 - xd) - 30, 2),
                total_bars=len(collected),
                X_plate_hits=sum(v["X_plate_hit"] for v in collected),
                Y_plate_hits=sum(v["Y_plate_hit"] for v in collected),
                X_main_min_mm=mn("X_main_gap_mm"),
                X_side_min_mm=mn("X_side_bar_gap_mm"),
                Y_side_min_mm=mn("Y_side_bar_gap_mm"),
                Y_main_min_mm=mn("Y_main_gap_mm"),
                Y_link_cover_mm=mn("edge_minus_bar_and_link_mm"),
                status="HELD",
            )
        )
        for required in (40, 50, 60):
            gap = mn("wall_side_hoop_gap_mm")
            ties.append(
                dict(
                    **common,
                    requested_gap_mm=required,
                    wall_side_hoop_mm=gap,
                    wall_boundary_vertical_mm=mn("wall_boundary_gap_mm"),
                    side_leg_gap_only=(
                        "OUTSIDE WALL"
                        if collector
                        else "MET" if gap >= required else "SHORT"
                    ),
                    crossing_12_at_100_best_mm="" if collector else 24,
                    crossing_20_at_125_best_mm="" if collector else 32.5,
                    crossing_gap_only=(
                        "OUTSIDE WALL" if collector else "SHORT IF INTERSECTING"
                    ),
                    status="HELD",
                )
            )
check(len(returns) == 28 and len(results) == 40)
check(
    all(
        r["X_plate_hits"] == 0
        and r["Y_plate_hits"] == 0
        and r["Y_link_cover_mm"] == 40
        and r["Y_main_min_mm"] == 40
        for r in results
        if r["plan"] == "Collector80"
    )
)
check(
    all(
        r["X_plate_hits"] == 10 and r["Y_plate_hits"] == 0
        for r in results
        if r["plan"] == "B100"
    )
)
dest.mkdir(parents=True, exist_ok=False)
for name, rows in [
    ("Sources", sources),
    ("Returns", returns),
    ("Fit", results),
    ("Bars", detail),
    ("SideBars", sidebars),
    ("Ties", ties),
]:
    put(name, rows)
    print(name, len(rows))
