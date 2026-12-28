"""Common M45 steel proposal. [REF docs/validation/CHS457_BARS.md]"""

import json
from collections import Counter
from html import escape
from math import isclose, sqrt
from pathlib import Path

from components.nbc105 import chs457, chs457_net, chs457_walls
from components.nbc105.p28_linear import NAMES, SLAB_MM, require, rows, save, sha256_file

GROUPS = ("gravity", "ULS_gravity", "ESM_ULS", "MRSM_ULS", "ESM_SLS", "MRSM_SLS")


def links():
    """M45 files. [REF docs/validation/CHS457_BARS.md]"""
    return {
        "Reactions45": (
            "M45 · model and equilibrium",
            ("Materials", "Balance", "Summary"),
        ),
        "BeamBars": (
            "M45 · ordinary beams",
            ("Members", "Marks", "Schedule", "Ends", "Summary"),
        ),
        "ColumnBars": (
            "M45 · columns and joints",
            ("Types", "Schedule", "Checks", "Joints", "Summary"),
        ),
        "WallBars": (
            "M45 · walls and openings",
            ("Bands", "Schedule", "Openings", "Checks", "Summary"),
        ),
        "CouplingBars": ("M45 · coupling beams", ("Schedule", "Checks", "Summary")),
    }


def materials(source, study):
    """Audit the pinned RC scripts. [REF docs/validation/CHS457_BARS.md]"""
    e = 5e6 * sqrt(45)
    audited = []
    for name in NAMES:
        script = source / "OpenSees_Python" / "20261226_132221_836049" / (name + ".py")
        run = study / "Run" / name
        _, trial = chs457_walls._identity(run, name)
        chs457_net.check_grade(json.loads((run / "Trial.json").read_bytes()), 45)
        require(sha256_file(script) == chs457.SOURCE[name], "changed base script")
        counts = Counter()
        for line in script.read_text(encoding="utf-8").splitlines():
            t = line.strip()
            if t.startswith("ops.element('elasticBeamColumn', "):
                a, mod = map(float, t.split(", ")[4:6])
                area = round(a, 5)
                if area in (0.48, 1.21, 1.5625):
                    require(isclose(mod, e, rel_tol=1e-6), "frame modulus")
                    counts[area] += 1
            elif t.startswith("ops.element('ElasticTimoshenkoBeam', "):
                require(
                    isclose(float(t.split(", ")[4]), e, rel_tol=1e-6), "coupler modulus"
                )
                counts["coupler"] += 1
            elif t.startswith("ops.section('ElasticMembranePlateSection', "):
                parts = t.split(", ")
                tag = int(parts[1])
                modulus, thickness = float(parts[2]), float(parts[4])
                if tag == 500000:
                    require(thickness == 0.6, "gross reference wall")
                    counts[round(modulus / e, 5)] += 1
                if tag == 500001:
                    require(
                        isclose(modulus * thickness, e * 0.14, rel_tol=1e-6),
                        "slab membrane",
                    )
                    counts["slab"] += 1
                if tag == 8001280:
                    require(thickness == 0.028 and modulus == 2e8, "plate")
                    counts["plate"] += 1
        require(
            counts
            == Counter(
                {
                    0.48: 6600,
                    1.21: 600,
                    1.5625: 300,
                    "coupler": 400,
                    0.5: 1,
                    0.7: 1,
                    "slab": 2,
                    "plate": 2,
                }
            ),
            "RC coverage",
        )
        audited.append(
            {
                "layout": name,
                "trial": trial,
                "base_script": chs457.SOURCE[name],
                "fck_MPa": 45,
                "E_kPa": e,
                "beam_segments": 3300,
                "col_1100": 300,
                "col_1250": 150,
                "coupling_beams": 100,
                "wall_ULS": 0.50,
                "wall_SLS": 0.70,
                "reference_shell_mm": 600,
                "net_concrete_mm": 572,
                "plate_mm": 28,
                "slab_mm": SLAB_MM,
            }
        )
    save(study / "Reactions45/Materials.csv", audited)


def build(source, study):
    """Recalculate schedules without launching a solver. [REF docs/validation/CHS457_BARS.md]"""
    from components.nbc105 import chs457_beam_bars as beam
    from components.nbc105 import chs457_column_bars as column
    from components.nbc105 import chs457_coupling_bars as coupling
    from components.nbc105 import chs457_reactions as reactions
    from components.nbc105 import chs457_wall_bars as wall

    source, study = Path(source), Path(study)
    materials(source, study)
    reactions.build(source, study, study / "Reactions45", grade=45)
    wall.build(study)
    coupling.build(study)
    beam.build(source, study, study / "BeamBars")
    column.build(source, study, study / "ColumnBars")
    return _tables(study)


def _tables(out):
    data = {
        f: rows(out / f / "Schedule.csv")
        for f in ("BeamBars", "ColumnBars", "WallBars", "CouplingBars")
    }
    layout = rows(out / "Forces/Layouts.csv")
    mat = rows(out / "Reactions45/Materials.csv")
    balances = rows(out / "Reactions45/Summary.csv")
    require(
        len(layout) == len(mat) == len(balances) == 7
        and all(
            r["layout"] == m["layout"] == b["layout"] == name
            and r["trial"] == m["trial"] == b["trial"]
            and m["base_script"] == chs457.SOURCE[name]
            and m["fck_MPa"] == "45"
            and b["supports"] == "32"
            and b["signed_cases"] == "34"
            for name, r, m, b in zip(NAMES, layout, mat, balances, strict=True)
        ),
        "M45 source mismatch",
    )
    for folder, key, n in [
        ("BeamBars", "beam", 750),
        ("ColumnBars", "column", 450),
        ("WallBars", "pier", 225),
        ("CouplingBars", "member", 100),
    ]:
        group = data[folder]
        require(
            len(group) == (1786 if key == "beam" else n)
            and len({(r[key], r.get("zone")) for r in group}) == len(group)
            and len({r[key] for r in group}) == n,
            "missing or repeated position",
        )
        require(
            {int(r.get("level") or r["storey"]) for r in group} == set(range(1, 26)),
            "missing storey",
        )
    summaries = {}
    for folder, members in data.items():
        summary = rows(out / folder / "Summary.csv")
        if folder == "CouplingBars":
            require(
                [r["layout"] for r in summary] == list(NAMES)
                and all(r["checked"] == "100" for r in summary),
                "missing coupling check",
            )
            summaries[folder] = {r["layout"]: r for r in summary}
        else:
            groups = (*GROUPS, "IS_INITIAL") if folder == "WallBars" else GROUPS
            by = {
                (r.get("layout") or r["model"], r.get("action") or r["group"]): r
                for r in summary
            }
            require(
                len(by) == len(summary)
                and set(by) == {(n, g) for n in NAMES for g in groups}
                and all(
                    int(r.get("checked") or r["positions"]) == len(members)
                    for r in summary
                ),
                "missing family actions",
            )
            summaries[folder] = by
    return data, summaries


def _bars(r):
    extra = (
        f" + {r['extra_each_end']}Ø{r['extra_mm']}" if int(r["extra_each_end"]) else ""
    )
    return [
        f"{r['bars_each_end']}Ø{r['end_mm']}" + extra,
        f"{float(r['end_ratio']) * 100:.2f}%",
        f"Ø{r['hoop_mm']} @ {r['hoop_pitch_mm']}",
        f"Ø{r['web_mm']} @ {r['spacing_mm']}",
        f"Ø{r['horizontal_mm']} @ {r['horizontal_pitch_mm']}",
    ]


def _floors(data, table):
    parts = []
    for level in range(1, 26):

        def at(family, level=level):
            return [
                r for r in data[family] if int(r.get("level") or r["storey"]) == level
            ]

        beam = table(
            (
                "Beam",
                "Zone",
                "Mark",
                "Top",
                "Bottom",
                "Links",
                "Critical force case",
                "Use",
            ),
            (
                [
                    r["beam"],
                    r["zone"],
                    r["mark"],
                    r["top"],
                    r["bottom"],
                    r["links"],
                    r["analysis_case"],
                    f"{float(r['analysis_use']):.4f}",
                ]
                for r in at("BeamBars")
            ),
        )
        col = table(
            (
                "Column",
                "Grid x, y (m)",
                "Size",
                "Bars",
                "Links",
                "P–M case",
                "Shear case",
                "Use",
            ),
            (
                [
                    r["column"],
                    f"{r['x_m']}, {r['y_m']}",
                    r["size_mm"],
                    f"{r['bars']}Ø{r['bar_mm']}",
                    f"Ø{r['hoop_mm']} @ {r['pitch_mm']}",
                    r["pm_layout"] + " " + r["pm_case"],
                    r["v_layout"] + " " + r["v_case"],
                    f"{float(r['use']):.4f}",
                ]
                for r in at("ColumnBars")
            ),
        )
        wall = table(
            (
                "Pier",
                "Each end",
                "Ratio",
                "Hoops",
                "Web V",
                "Web H",
                "Vertical use",
                "Net shear",
                "Shear case",
            ),
            (
                [
                    r["pier"],
                    *_bars(r),
                    f"{float(r['peak']):.4f}",
                    f"{float(r['net_index']):.4f}",
                    r["shear_layout"] + " " + r["shear_case"],
                ]
                for r in at("WallBars")
            ),
        )
        cb = table(
            (
                "Coupler",
                "Mark",
                "Each diagonal",
                "Angle",
                "Hoops",
                "Anchor each end",
                "Critical case",
                "Area use",
            ),
            (
                [
                    r["member"],
                    r["mark"],
                    f"{r['each_diagonal_bars']}Ø{r['db_mm']}",
                    r["angle_deg"] + "°",
                    f"Ø{r['hoop_mm']} @ {r['spacing_mm']}",
                    r["anchor_each_end_mm"],
                    r["layout"] + " " + r["case"],
                    f"{float(r['peak']):.4f}",
                ]
                for r in at("CouplingBars")
            ),
        )
        parts.append(
            f'<div data-floor="{level}" {"" if level == 1 else "hidden"}><h3>Storey {level} · Common M0–M6</h3>{col}{wall}{cb}<details><summary>Show beam zones</summary>{beam}</details></div>'
        )
    options = "".join(f'<option value="{i}">Storey {i}</option>' for i in range(1, 26))
    return f"""<label>Member lookup &nbsp; <select id="bars-floor">{options}</select></label>
    {"".join(parts)}<script>document.getElementById('bars-floor').onchange=function(){{
    for (const row of document.querySelectorAll('#m45-bars [data-floor]')) row.hidden=row.dataset.floor!==this.value
    }}</script>"""


def render(out, table):
    """Link the four families to one common schedule. [REF docs/validation/CHS457_BARS.md]"""
    data, s = _tables(out)
    wall = s["WallBars"]
    records = []
    for name in NAMES:
        for action in ("MRSM_ULS", "ESM_ULS"):
            w = wall[name, action]
            b = s["BeamBars"][name, action]
            c = s["ColumnBars"][name, action]
            cb = s["CouplingBars"][name]
            records.append(
                [
                    name,
                    action,
                    *(
                        f"{float(x):.4f}"
                        for x in (
                            b["peak"],
                            c["peak"],
                            w["peak"],
                            w["gross_index"],
                            w["net_index"],
                            cb[action + "_peak"],
                        )
                    ),
                    w["gross_index_over"],
                ]
            )
    control = table(
        (
            "Layout",
            "ULS",
            "Beam",
            "Column",
            "Wall vertical",
            "Shear gross",
            "Shear net",
            "Diagonals",
            "Gross > 1",
        ),
        records,
    )
    bands = table(
        ("Pier (mm)", "Storeys", "Each end", "Ratio", "End hoops", "Web V", "Web H"),
        (
            [r["length_mm"], r["from_storey"] + "–" + r["to_storey"], *_bars(r)]
            for r in rows(out / "WallBars/Bands.csv")
        ),
    )
    web = sum(int(wall[name, "ESM_ULS"]["gross_index_over"]) for name in NAMES)
    files = "".join(
        f'<a href="{folder}/{key}.csv">{escape(title)}</a>'
        for folder, key, title in (
            ("BeamBars", "Members", "750 beams"),
            ("BeamBars", "Marks", "Beam marks"),
            ("BeamBars", "Ends", "Anchors"),
            ("ColumnBars", "Types", "Column cages"),
            ("ColumnBars", "Joints", "Joint ties"),
            ("WallBars", "Schedule", "225 piers"),
            ("WallBars", "Openings", "Opening trim"),
            ("CouplingBars", "Schedule", "100 couplers"),
            ("Reactions45", "Materials", "M45 audit"),
            ("Reactions45", "Balance", "Reactions"),
        )
    )
    return f"""<section id="m45-bars"><h2>All M45 · Common reinforcement for M0–M6</h2>
    <p>One proposal per physical position. Dimensions and pitches in mm. Reinforcement yield strength 500 MPa.
    M45 reference forces use a 600 mm concrete shell plus a centred 28 mm plate. Net concrete checks use 572 mm.
    The M60 comparison below uses different wall stiffness.</p>{files}
    <aside><b>Design review open</b> · {web} gross ULS ESM shear exceptions. Review 2 m piers, dense boundaries, plate transfer,
    column splices and beam returns. Coupling bars conflict at the jambs and require a revised cage width. These bars have not been applied to the nonlinear model.</aside>
    <h3>Peak section ratios · MRSM governs, ESM comparison</h3>{control}
    <p>Beam ratios here cover the force cases. See the beam summary for common link checks.
    Coupling ratios cover diagonal steel area. The tables below the M60 comparison retain the earlier design for reference.
    Gravity, SLS and separate initial stability records are in the <a href="#data">data files</a>.</p>
    <h3>Wall bands · two curtains</h3>{bands}
    <p>Columns use 40Ø32 through storey 13, then 40Ø25 with a staggered transition at 14. Check extra ties at four storey 12 joints.
    Keep transfer beam marks at 12, 13, 24 and 25. End bars are per boundary. Web steel is per face.</p>
    {_floors(data, table)}</section>"""
