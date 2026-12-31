"""T3 column checks using published tables only. Run from the repo root with a fresh destination.

[REF docs/source/docs/validation/20261231_REVIEW62/interaction62.py.md]
Squash strengths follow components/nbc105/member_strengths.py::_squash. The separate plain
0.80 P0 and sampled interaction references follow 20261230_CONFINED_STRENGTH/confined_columns.py.
The 0.40 fck Ag comparison uses record_demands.py's factored-design reference on recorded forces.
No simultaneous force is inferred from a member envelope. No interaction curve is fitted.
"""

from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path("REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050")
TABLES = Path("docs/validation/20261230_FINAL_SIZES/Tables")
PINS = {
    "Map.csv": "56e6179051b96e932bdd647b3810fc273b8ee83c9909ca3e4205024d36b1d4eb",
    "Sections.csv": "840dbe733dbd3a149059fba40ab19fc0684bd2f9eb4e79330cbac615184565fb",
    "FrameCores60.csv": "86ecccc5c3857c830c2c363a9abffdd5c2eb0f79859bd6ac1b887aa32f268233",
    "Column_Strength.csv": "5ea9738d7f60543ee7531480eb0dfe24d14f135e66f2cd71c6018f926fc6bfca",
    "M0Column60.csv": "96d93dcb9f72b41f23deadf1a4aed159ae9a5e2a42c93651b4975502fd550309",
    "M0ColumnFlags60.csv": "2e2e1318441e6c20d3a0f4a58911a91c19b89046e9a7408661f979b25e316a79",
    "M2Column59.csv": "d88fd39082498247cf214a11cbb6123cb4ef135fed6c2e821261751e1d3b01ae",
    "M2ColumnFlags59.csv": "e49ad66cc4e3514bc35b963a370b3b5bddf5a8ea1a4844d1f22e6f8f13bdcd33",
    "M4Column58.csv": "9b44f069a3aef0b8da0c8bfe5ad1ff4f6fd4b6b095ca150323871548d40c28dd",
    "M4ColumnFlags58.csv": "ddc17911ef62460fb1356bd4c744644382c3f59c5581fba5c3ef882679ce78ec",
    "M5Column59.csv": "ffa3225322bf86779fffaafeb75f339dd5c1f7f75dc4c8ac388cca069b80e703",
    "M5ColumnFlags59.csv": "3591ba9d4eade9a125d59d5ad370e8cdae90d580fc55705ffe87c9141df94476",
    "M6Column59.csv": "0a390dde412427f7edd9bbda6f7108649e72bad2dd968d06d3bccf2171fbaa90",
    "M0": "f41d5968a2c443d386d675a123308f56ba2de4d0e77b698a9504fa5c04eeea8b",
    "M2": "8bbcef7dd6aee58c48fafce31cb16419dfc0c9b2295bcc3e332c3772ae674feb",
    "M4": "1da6b129dbd807192c5d80df0166bb11e575b5e67f495e59857183a5cb14ed95",
    "M5": "686d84dc6b5ff3b66f0f0d900ca135d63a24c2714203c0088ff9573f0288a44b",
    "M6": "6691202d5c709f0798053d2fe93232fe197adc31cd8333d08654057f48d938e0",
}


def _data(path, layout=None):
    data = path.read_bytes()
    if not layout:
        data = data.replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == PINS[layout or path.name], path
    return (
        io.BytesIO(data)
        if layout
        else list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    )


def _sheet(book, name):
    # Pinned workbook files store sheets in tab order. Read only the two compact tables.
    meta = ET.fromstring(book.read("xl/workbook.xml"))
    n = [s.get("name") for s in meta.findall(".//{*}sheet")].index(name) + 1
    root = ET.fromstring(book.read(f"xl/worksheets/sheet{n}.xml"))
    strings = (
        [
            "".join(s.itertext())
            for s in ET.fromstring(book.read("xl/sharedStrings.xml"))
        ]
        if "xl/sharedStrings.xml" in book.namelist()
        else []
    )

    def value(c):
        v = c.findtext("{*}v")
        if c.get("t") == "s":
            return strings[int(v)]
        return "".join(c.itertext()) if c.get("t") == "inlineStr" else v

    return [[value(c) for c in r.findall("{*}c")] for r in root.findall(".//{*}row")]


def _sections():
    mapping = {
        r["member"]: r["matched_id"]
        for r in _data(TABLES / "Map.csv")
        if r["kind"] == "COLUMN"
    }
    cores = {
        int(r["bar_count"]): r
        for r in _data(ROOT / "REVIEW_60/FrameCores60.csv")
        if r["family"] == "COLUMN"
    }
    cases = {}
    for r in _data(TABLES / "Sections.csv"):
        if r["kind"] != "COLUMN":
            continue
        bars = json.loads(r["fibres_y_z_mm_area_mm2"])
        assert Counter((x, y, a) for x, y, a in bars) == Counter(
            (-y, x, a) for x, y, a in bars
        )
        core, steel = cores[len(bars)], sum(a for x, y, a in bars)
        count = list(mapping.values()).count(r["id"])
        assert count == int(core["elements"]) and abs(steel - float(r["As_mm2"])) < 1e-6
        assert (
            float(r["width_mm"]) == float(r["depth_mm"]) == 1300
            and float(r["fy_MPa"]) == 550
        )
        assert float(r["fck_MPa"]) == 45 and float(core["plain_MPa"]) == 36
        assert all(
            float(r[a]) == float(core[b])
            for a, b in (
                ("link_mm", "hoop_mm"),
                ("cover_mm", "cover_mm"),
                ("pitch_mm", "pitch_mm"),
                ("legs_y", "legs_y"),
                ("legs_z", "legs_z"),
                ("tie_bar_mm", "restrained_bar_mm"),
            )
        )
        inside = (1300 - 2 * float(r["cover_mm"]) - float(r["link_mm"])) ** 2
        fcc, ty, plain = (
            float(core["fcc_MPa"]),
            550 * steel / 1000,
            36 * (1300**2 - steel) / 1000,
        )
        cases[r["id"]] = dict(
            cage=r["id"],
            columns=count,
            bars=len(bars),
            steel_mm2=steel,
            core_mm2=inside,
            fcc_MPa=fcc,
            tension_kN=ty,
            plain_kN=plain + ty,
            confined_kN=fcc * (inside - steel) / 1000 + ty,
            cap_080P0_kN=0.8 * (0.85 * plain + ty),
        )
    assert len(mapping) == 450 and len(cases) == 4
    return {i: cases[key] for i, key in mapping.items()}, list(cases.values())


def _audit(layout, rev, published, cages, events):
    folder = ROOT / f"REVIEW_{rev}"
    (book_path,) = folder.glob("*.xlsx" if rev == 58 else f"*_{layout}_*.xlsx")
    with ZipFile(_data(book_path, layout)) as book:
        table, examples = _sheet(book, "Columns"), _sheet(book, "Section strengths")
    assert table[2][3:5] == ["Axial compression (kN)", "Axial tension (kN)"]
    for r in examples[3:]:
        if r[0] == "Columns":
            s = cages[r[2]]
            assert math.isclose(s["plain_kN"], float(r[6])) and math.isclose(
                s["confined_kN"], float(r[7])
            )
    peak = {r[1]: r for r in table[3:]}
    assert peak.keys() == cages.keys() and len(table) == 453
    cap = 0.4 * 45 * 1300**2 / 1000
    largest = 0.4 * 50 * 1400**2 / 1000
    high = {k for k, r in peak.items() if float(r[3]) > cap}
    ends = _data(folder / f"{layout}Column{rev}.csv")
    flags = _data(folder / f"{layout}ColumnFlags{rev}.csv") if layout != "M6" else []
    assert len(ends) == float(published["ends"]) == 900
    assert {(r["column"], r["end"]) for r in ends} == {
        (k, e) for k in cages for e in "IJ"
    }
    assert sum(int(r["above"]) for r in ends) == len(flags)
    for r in ends + flags:
        p = peak[r["column"]]
        assert p[0] == r["storey"] and published["run"] == r["job"]
        assert -float(p[4]) - 0.01 <= float(r["compression_kN"]) <= float(p[3]) + 0.01
        assert (
            abs(float(r["My_kNm"])) <= float(p[8]) + 0.001
            and abs(float(r["Mz_kNm"])) <= float(p[9]) + 0.001
        )
    flagged = {r["column"] for r in flags}
    for r in ends:
        if not int(r["above"]):
            continue
        k, end = r["column"], r["end"]
        here = [q for q in flags if q["column"] == k and q["end"] == end]
        assert len(here) == len({v["record_s"] for v in here}) == int(r["above"])
        assert min(float(q["ratio"]) for q in here) > 1 and max(
            float(q["ratio"]) for q in here
        ) == float(r["ratio"])
        n = [float(q["compression_kN"]) for q in here]
        # Minimum M(N) required by the sampled straight-line interaction criterion.
        # My and Mz come from one simultaneous signed row, never from independent peaks.
        demand = lambda q: abs(float(q["My_kNm"])) + abs(float(q["Mz_kNm"]))
        point = max(here, key=demand)
        events.append(
            dict(
                layout=layout,
                column=k,
                end=end,
                storey=r["storey"],
                bars=cages[k]["bars"],
                flags=len(n),
                tensile=sum(a < 0 for a in n),
                zero=n.count(0),
                min_N_kN=min(n),
                max_N_kN=max(n),
                max_C_over_080P0=max(0, max(n)) / cages[k]["cap_080P0_kN"],
                max_T_over_FyAs=max(0, -min(n)) / cages[k]["tension_kN"],
                max_required_M_kNm=demand(point),
                simultaneous_N_kN=point["compression_kN"],
                required_M_record_s=point["record_s"],
                confined_PMM_argmax="Unavailable",
            )
        )
    out = dict(
        layout=layout,
        members=len(peak),
        reversed=sum(float(p[4]) > 0 and float(p[3]) > 0 for p in peak.values()),
        max_compression_kN=max(float(p[3]) for p in peak.values()),
        reference_kN=cap,
        over_reference=len(high),
        highest_storey_over=max(int(peak[k][0]) for k in high),
        fixed_force_ceiling_kN=largest,
        over_ceiling=sum(float(p[3]) > largest for p in peak.values()),
        sampled_ends=len(ends),
        tensile_at_design_peak=sum(float(r["compression_kN"]) < 0 for r in ends),
        zero_at_design_peak=sum(float(r["compression_kN"]) == 0 for r in ends),
        PMM_flags=len(flags),
        flagged_members=len(flagged),
        shared_with_axial=len(high & flagged),
        tension_curve_reserve_kN=min(
            0.97 * cages[k]["tension_kN"] - float(p[4]) for k, p in peak.items()
        ),
        compression_curve_reserve_kN=55000 - max(float(p[3]) for p in peak.values()),
        sampled_080P0_reported=published["axial_use"],
        sampled_confined_PMM_reported=published["M45_confined_use"],
    )
    for name, i in (("cap_080P0", 3), ("confined", 3), ("tension", 4)):

        def ratio(k):
            return float(peak[k][i]) / cages[k][name + "_kN"]

        k = max(peak, key=ratio)
        out[name + "_use"], out[name + "_column"], out[name + "_storey"] = (
            ratio(k),
            k,
            peak[k][0],
        )
        out[name + "_over"] = sum(ratio(j) > 1 for j in peak)
    return out


def main(target):
    """[REF docs/source/docs/validation/20261231_REVIEW62/interaction62.py.md]"""
    cages, sections = _sections()
    reported = {
        r["run"].split("_")[1]: r
        for r in _data(ROOT / "FINAL_SIZES/Column_Strength.csv")
    }
    events = []
    summaries = [
        _audit(key, rev, reported[key], cages, events)
        for key, rev in (("M0", 60), ("M2", 59), ("M4", 58), ("M5", 59), ("M6", 59))
    ]
    target.mkdir(parents=True, exist_ok=True)
    for name, data in (
        ("ColumnEnvelope62", summaries),
        ("ColumnDemand62", events),
        ("ColumnCages62", sections),
    ):
        with (target / (name + ".csv")).open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled.")
    main(Path(sys.argv[1]))
