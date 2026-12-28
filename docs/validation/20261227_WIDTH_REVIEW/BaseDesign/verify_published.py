"""Offline check of published M0 CSVs. No solver, model, NumPy or network required."""
import csv
import hashlib
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent
SOURCES = {
    750: "6b3024cfd612b6705eb5b54a12957d411be2cbc54ca25e1ab82a3973c191071d",
    800: "a92d5c402fed09c10a15631962b0d840d439141ed6bd9e58dbe8f1731c413471",
}
PACKS = {
    ("Standard", 750): "452ad209c95dc19911eeb381721f98a6cf0b393c52753ef955874509c522b809",
    ("Standard", 800): "9babe1576e6d2a55280b0d03ed82859742a303c3817d4e379233d3db105b0cd2",
    ("Reserve95", 750): "1e20f243ad75c5a74efd373678decfc92f4bb245607a3295dfbbfb406d5f3c79",
    ("Reserve95", 800): "a51102e9c1825b0c9c420caf989b25a34a2655f3cc9f51367830a35ba2a189cd",
}


def digest(paths):
    receipt = hashlib.sha256()
    for path in sorted(paths, key=lambda x:x.name.lower()):
        receipt.update(path.name.encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n"))
    return receipt.hexdigest()


def close(x, y):
    assert math.isclose(float(x), float(y), rel_tol=1.e-9, abs_tol=1.e-7), (x, y)


def check(case, width):
    if not __debug__:
        raise RuntimeError("Run without -O, assertions are required")
    folder = BASE / case / f"U{width}"
    files = list(folder.glob("*.csv"))
    assert digest([folder / "Sources.csv"]) == SOURCES[width], f"Source mismatch in {folder}"
    assert len(files) == 12 and digest(files) == PACKS[case, width], f"Changed CSV set in {folder}"
    def table(name):
        with (folder / (name + ".csv")).open(newline="", encoding="utf-8-sig") as stream:
            return list(csv.DictReader(stream))

    source, = table("Sources")
    summary, = table("Result")
    assert source["layout"] == "M0" and source["folders"] == "49" and source["groups"] == "41"
    assert abs(float(source["error_kN"])) < 1.e-7
    groups = table("Groups")
    cases = {r["name"] for r in groups}
    assert len(cases) == len(groups) == 41 and all(n.startswith("M0 ") for n in cases)
    for prefix, count in (("ULS_GRAVITY", 1), ("ESM_", 12), ("MRSM_", 12),
                          ("FRAME25_ULS_", 8), ("FRAME25_PD_ULS_", 8)):
        assert sum(n.startswith("M0 " + prefix) for n in cases) == count
    assert all((r["signed"] == "False") == ("MRSM_" in r["name"]) for r in groups)
    cap = .95 if case == "Reserve95" else 1.
    b, c, joints = table("Beams"), table("Columns"), table("Joints")
    spans = {(r["beam"], r["zone"]):r for r in b}
    assert len(spans) == len(b) == 1750 and len({k for k,z in spans}) == 750
    assert len(c) == len({r["column"] for r in c}) == len({r["segment"] for r in c}) == 450
    assert len(joints) == len({(r["node"], r["direction"]) for r in joints}) == 900
    assert all(not row["reason"] and float(row["use"]) <= cap for row in b+c)
    for r in b:
        assert r["hog_case"] in cases and r["sag_case"] in cases
        assert (int(r["width_mm"]),int(r["depth_mm"]),int(r["grade_MPa"])) == (width,1000,550)
        assert float(r["factor"]) == 1 and float(r["pull_kN"]) == float(r["max_pull_kN"]) == 0
        s,e = (spans[r["beam"],z] for z in ("START","END"))
        sway = 1.4 * max(float(s["hog_resistance_kNm"])+float(e["sag_resistance_kNm"]),
                         float(s["sag_resistance_kNm"])+float(e["hog_resistance_kNm"])) / float(r["sway_m"])
        close(sway, r["sway_kN"])
        capacity = float(r["gravity_kN"]) + sway
        close(capacity, r["capacity_kN"])
        design = 1.05 * max(float(r["analysis_kN"]), capacity)
        close(design, r["design_kN"])
        d = min(float(r[f+"_d_mm"]) for f in ("top","bottom"))
        tau = 1000 * (design + 1600 * float(r["T_kNm"])/width)/(width*d)
        close(tau, r["tau_MPa"])
        assert tau <= 4.0 and int(r["links"]) in (4,6)
        for face in ("top","bottom"):
            db = float(r[face+"_diameter_mm"])
            assert db in (36,40) and int(r[face+"_inner"]) == 0
            close(float(r[face+"_area_mm2"]), math.pi*db**2/4 * int(r[face+"_outer"]))
            close(float(r[face+"_d_mm"]), 959 - float(r["inward_mm"]) - db/2)
        flex = max(float(r[f+"_demand_kNm"])/float(r[f+"_resistance_kNm"]) for f in ("hog","sag"))
        close(flex, r["flexure"])
        close(max(flex, float(r["links_use"])), r["use"])
    for r in c:
        assert r["case"] in cases and r["beside_brace"] == "False" and float(r["brace_factor"]) == 1
        assert float(r["longitudinal_fy_MPa"]) == 550 and float(r["fck_MPa"]) == 45
        assert float(r["size_mm"]) == 1300 and int(r["bars"]) == int(r["n36"]) in (20,28)
        close(math.pi*36**2/4*int(r["bars"])/1300**2, r["steel_ratio"])
    assert sum(r["roof"] == "True" for r in joints) == 36
    for r in joints:
        assert r["joint_shear"] == "PASS" and float(r["joint_shear_kN"]) <= float(r["joint_strength_kN"])
        assert float(r["joint_steel_needed_mm2"]) <= float(r["joint_steel_provided_mm2"])
        if r["roof"] == "True":
            assert r["strong_column"] == "WAIVED_AT_ROOF"
        else:
            assert r["strong_column"] == "PASS" and float(r["ratio"]) > float(r["needed"])
    close(min(float(r["ratio"]) for r in joints if r["roof"] == "False"), summary["min_ratio"])
    for key,rows,field in (("maxB",b,"use"),("maxC",c,"use"),("peak_tau",b,"tau_MPa")):
        close(max(float(r[field]) for r in rows),summary[key])
    for kind,expected,col in (("Crossings",900,"gap_mm"),("WallCrossings",200,"gap_mm"),("Lanes",1800,"projected_gap_mm")):
        rows = table(kind)
        assert len(rows)==expected and min(float(r[col]) for r in rows) >= 25
    ends = table("WallEnds")
    assert len(ends) == 500 and len({r["beam"] for r in ends}) == 250
    assert all(r["anchorage"] == "HOLD_NO_P36_PENETRATION" and float(r["wall_face_to_plate_mm"]) == 282 for r in ends)
    assert len(table("CriticalDepth")) == 3500
    print(case, width, "verified 1750 beam zones, 450 columns, 900 joint directions. 250 P36 anchorage holds.")


if __name__ == "__main__":
    for variant, mm in PACKS:
        check(variant, mm)
