"""Wall-pier force envelope from an ETABS 'Pier Forces' export, checked against the NBC 105:2025 Annex A 5.3 boundary-element stress trigger.

[REF NBC105-2025 Annex A 5.3 printed p.78 (components/nbc105/annex_a_rc_detailing.py::rc_wall_boundary_element_requirement): boundary elements where extreme compression > 0.2 fck from a gross-section linear elastic calculation]
[REF docs/source/tools/pier_demand_from_etabs.py.md]
The pier plan section is rebuilt from the wall shells of the exported model (connected wall panels once the lintel objects are removed), as thin segments of the wall
thickness. ETABS pier local axes are NOT in the table, so the extreme-fibre stress is bounded by adding both moments' contributions on the better and the worse
axis assignment; a pier is flagged only when even the lower bound exceeds the trigger. The workbook is never copied or committed.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TRIGGER_FCK = 0.2   # NBC 105:2025 Annex A 5.3


def pier_sections(model_json, lintel_ids, *, z_max=3.8):
    """{label: dict(area, ix, iy, cx, cy, half_depth_x, half_depth_y, length_x, length_y)} for the connected wall components of the lowest storey, ordered by x."""
    d = json.loads(Path(model_json).read_text(encoding="utf-8"))
    nodes = d["nodes"]
    shells = [s for s in d["shells"] if s["category"] == "SHEAR WALL" and str(s["object"]) not in lintel_ids
              and all(-1e-6 <= nodes[str(n)][2] <= z_max + 1e-6 for n in s["nodes"])]
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for s in shells:
        for n in s["nodes"][1:]:
            parent[find(n)] = find(s["nodes"][0])
    comps = defaultdict(list)
    for s in shells:
        comps[find(s["nodes"][0])].append(s)
    out = []
    for sl in comps.values():
        segs = set()
        t = sl[0]["properties"]["thickness"]
        for s in sl:
            pts = sorted({(round(nodes[str(n)][0], 4), round(nodes[str(n)][1], 4)) for n in s["nodes"]})
            if len(pts) == 2:
                segs.add((pts[0], pts[1]))
        a = sum(math.dist(p, q) * t for p, q in segs)
        cx = sum(math.dist(p, q) * t * (p[0] + q[0]) / 2 for p, q in segs) / a
        cy = sum(math.dist(p, q) * t * (p[1] + q[1]) / 2 for p, q in segs) / a
        ix = iy = 0.0
        lx = ly = 0.0
        xs, ys = [], []
        for p, q in segs:
            l = math.dist(p, q)
            mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            xs += [p[0], q[0]]; ys += [p[1], q[1]]
            if abs(p[1] - q[1]) < 1e-6:   # along x
                ix += l * t ** 3 / 12 + l * t * (my - cy) ** 2; iy += t * l ** 3 / 12 + l * t * (mx - cx) ** 2; lx += l
            else:
                ix += t * l ** 3 / 12 + l * t * (my - cy) ** 2; iy += l * t ** 3 / 12 + l * t * (mx - cx) ** 2; ly += l
        out.append(dict(area_m2=a, ix_m4=ix, iy_m4=iy, cx=cx, cy=cy, c_for_ix_m=max(max(ys) - cy, cy - min(ys)) + t / 2,
                        c_for_iy_m=max(max(xs) - cx, cx - min(xs)) + t / 2, length_along_x_m=lx, length_along_y_m=ly, thickness_m=t, x_range=(min(xs), max(xs))))
    out.sort(key=lambda r: r["cx"])
    return {f"P{i + 1}": r for i, r in enumerate(out)}


def read_envelope(xlsx_path):
    import openpyxl
    ws = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)["Pier Forces"]
    rows = list(ws.iter_rows(values_only=True))
    head = [str(c) for c in rows[1]]
    ix = {h: head.index(h) for h in ("Story", "Pier", "Output Case", "Case Type", "P", "V2", "V3", "M2", "M3")}
    env = defaultdict(lambda: dict(p_comp=0.0, v2=0.0, v3=0.0, m2=0.0, m3=0.0, case=None))
    for r in rows[3:]:
        if not r[0] or r[ix["Case Type"]] != "Combination":
            continue
        e = env[(r[ix["Story"]], r[ix["Pier"]])]
        e["p_comp"] = max(e["p_comp"], -float(r[ix["P"]]))      # ETABS: compression negative
        for k, c in (("v2", "V2"), ("v3", "V3"), ("m2", "M2"), ("m3", "M3")):
            if abs(float(r[ix[c]])) > e[k]:
                e[k] = abs(float(r[ix[c]]))
                if k == "m3":
                    e["case"] = r[ix["Output Case"]]
    return env


def boundary_check(env, sections, *, fck_mpa):
    """Per pier and storey: gross-section extreme compression, lower and upper bound over the two axis assignments (MPa) against 0.2 fck."""
    lim = TRIGGER_FCK * fck_mpa
    res = []
    for (story, pier), e in sorted(env.items(), key=lambda kv: (int("".join(c for c in kv[0][0] if c.isdigit()) or 0), kv[0][1])):
        s = sections[pier]
        a, ix, iy, cx_, cy_ = s["area_m2"], s["ix_m4"], s["iy_m4"], s["c_for_iy_m"], s["c_for_ix_m"]
        axial = e["p_comp"] / a / 1000.0
        # assignment 1: M3 about the x-axis (Ix), M2 about y; assignment 2 swapped. kN m / m3 = kPa
        s1 = axial + e["m3"] * cy_ / ix / 1000.0 + e["m2"] * cx_ / iy / 1000.0
        s2 = axial + e["m2"] * cy_ / ix / 1000.0 + e["m3"] * cx_ / iy / 1000.0
        lo, hi = min(s1, s2), max(s1, s2)
        res.append(dict(story=story, pier=pier, p_comp_kN=round(e["p_comp"]), v2_kN=round(e["v2"]), v3_kN=round(e["v3"]), m2_kNm=round(e["m2"]), m3_kNm=round(e["m3"]),
                        axial_only_mpa=round(axial, 2), sigma_lower_mpa=round(lo, 2), sigma_upper_mpa=round(hi, 2), limit_mpa=round(lim, 2),
                        boundary_required_even_at_lower_bound=bool(lo > lim), boundary_possible_at_upper_bound=bool(hi > lim)))
    return res


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("pier_xlsx", type=Path)
    p.add_argument("--model-json", type=Path, default=ROOT / "Saved_Project_V156" / "OpenSees_Complete_Model_Data_V118.json")
    p.add_argument("--lintels", type=Path, default=ROOT / "engineering" / "model_candidates" / "lintel_wall_objects.json")
    p.add_argument("--out-json", type=Path, required=True)
    p.add_argument("--fck", type=float, default=55.8)
    a = p.parse_args(argv)
    ids = {str(o["id"]) for o in json.loads(a.lintels.read_text(encoding="utf-8"))["objects"]}
    sec = pier_sections(a.model_json, ids)
    rows = boundary_check(read_envelope(a.pier_xlsx), sec, fck_mpa=a.fck)
    summary = {pier: dict(n_storeys=sum(1 for r in rows if r["pier"] == pier),
                          n_required_lower=sum(r["boundary_required_even_at_lower_bound"] for r in rows if r["pier"] == pier),
                          n_possible_upper=sum(r["boundary_possible_at_upper_bound"] for r in rows if r["pier"] == pier),
                          max_upper_mpa=max(r["sigma_upper_mpa"] for r in rows if r["pier"] == pier)) for pier in sec}
    res = dict(sections={k: {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in sec.items()}, summary=summary, rows=rows,
               assumptions="PIER LABELS P1-P3 ASSIGNED BY X ORDER; SECTION OF THE LOWEST STOREY USED FOR ALL; PIER LOCAL AXES UNKNOWN SO BOUNDS ARE GIVEN; NOT A DESIGN",
               status="GROSS_SECTION_SCREENING_NOT_ACCEPTANCE")
    a.out_json.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
