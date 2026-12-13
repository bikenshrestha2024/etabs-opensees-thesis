"""Wall-pier force envelope from an ETABS 'Pier Forces' export, checked against the NBC 105:2025 Annex A 5.3 boundary-element stress trigger.

[REF NBC105-2025 Annex A 5.3 printed p.78 (components/nbc105/annex_a_rc_detailing.py::rc_wall_boundary_element_requirement): boundary elements where extreme compression > 0.2 fck from a gross-section linear elastic calculation]
[REF docs/source/tools/pier_demand_from_etabs.py.md]
The pier plan section is rebuilt from the wall shells of the exported model (connected wall panels once the lintel objects are removed), as thin segments of the wall
thickness. The two axis permutations screen unknown local axes. Separate maxima are never treated as concurrent actions.
Only explicitly selected signed, simultaneous gross gravity-plus-earthquake rows support a concurrent stress screen.
"""
from __future__ import annotations

import argparse
import hashlib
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
            if s["properties"]["thickness"] != t or not math.isfinite(t) or t <= 0:
                raise ValueError("Uniform positive thickness required within each connected section")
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


def read_envelope(xlsx_path, *, concurrent_cases=()):
    """Keep coincident signed actions only for explicitly identified linear combinations.

    [REF docs/source/tools/pier_demand_from_etabs.py.md]
    """
    import openpyxl
    workbook = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        rows = list(workbook["Pier Forces"].iter_rows(values_only=True))
    finally:
        workbook.close()
    from components.validation.etabs_wall_combinations import require_consistent_combinations
    require_consistent_combinations(rows)
    head = [str(c) for c in rows[1]]
    ix = {h: head.index(h) for h in ("Story", "Pier", "Output Case", "Case Type", "P", "V2", "V3", "M2", "M3")}
    keys = ("P", "V2", "V3", "M2", "M3")
    units = [str(rows[2][ix[k]]).strip().lower().replace(" ", "").replace("-", "") for k in keys]
    if units != ["kn", "kn", "kn", "knm", "knm"]:
        raise ValueError("Pier force units must be kN and kN-m")
    requested = set(concurrent_cases)
    env = defaultdict(lambda: dict(p_comp=0., v2=0., v3=0., m2=0., m3=0., concurrent=[]))
    for row in rows[3:]:
        if not row[ix["Story"]] or row[ix["Case Type"]] != "Combination":
            continue
        e = env[row[ix["Story"]], row[ix["Pier"]]]
        case = row[ix["Output Case"]]
        p, v2, v3, m2, m3 = (float(row[ix[k]]) for k in keys)
        if not all(map(math.isfinite, (p, v2, v3, m2, m3))):
            raise ValueError("Nonfinite ETABS pier action")
        e["p_comp"] = max(e["p_comp"], -p)
        for k, value in zip(("v2", "v3", "m2", "m3"), (v2, v3, m2, m3)):
            e[k] = max(e[k], abs(value))
        if case in requested:
            step = row[head.index("Step Type")] if "Step Type" in head else None
            if step not in (None, "", "Step"):
                raise ValueError("Use simultaneous signed actions, excluding Max/Min envelopes")
            location = row[head.index("Location")] if "Location" in head else None
            e["concurrent"].append((case, location, -p, abs(m2), abs(m3)))
    if not env or any({v[0] for v in e["concurrent"]} != requested for e in env.values()):
        raise ValueError("Missing pier combinations or requested concurrent cases")
    return env


def _stress(section, p, m2, m3):
    # kN / m² -> MPa. Distances use the gross bounding box of the thin section.
    x = section["c_for_ix_m"] / section["ix_m4"]
    y = section["c_for_iy_m"] / section["iy_m4"]
    axial = p / section["area_m2"]
    return ((axial + m3*x + m2*y)/1000., (axial + m2*x + m3*y)/1000.)


def boundary_check(env, sections, *, fck_mpa):
    """[REF NBC105-2025 Annex A §5.3 p.78] Independent maxima are screening values only."""
    if not math.isfinite(fck_mpa) or fck_mpa <= 0:
        raise ValueError("Supply a positive characteristic concrete strength")
    lim = TRIGGER_FCK * fck_mpa
    res = []
    for (story, pier), e in sorted(env.items(), key=lambda kv: (int("".join(c for c in kv[0][0] if c.isdigit()) or 0), kv[0][1])):
        section = sections[pier]
        axial = e["p_comp"] / (1000.*section["area_m2"])
        lo, hi = sorted(_stress(section, e["p_comp"], e["m2"], e["m3"]))
        concurrent = None
        if e.get("concurrent"):
            records = [(case, loc, _stress(section, p, m2, m3)) for case, loc, p, m2, m3 in e["concurrent"]]
            concurrent = {"basis": "DECLARED_CONCURRENT_GROSS_CASES_ABSOLUTE_MOMENTS_BOUNDING_BOX"}
            for i in range(2):
                case, loc, values = max(records, key=lambda item: item[2][i])
                prefix = f"axis_{i+1}_"
                concurrent[prefix+"case"] = case
                concurrent[prefix+"location"] = loc
                concurrent[prefix+"peak_mpa"] = values[i]
                concurrent[prefix+"exceeds"] = values[i] > lim
        res.append(dict(story=story, pier=pier, p_comp_kN=e["p_comp"], v2_kN=e["v2"], v3_kN=e["v3"],
                        m2_kNm=e["m2"], m3_kNm=e["m3"], axial_only_mpa=round(axial, 4),
                        sigma_lower_mpa=round(lo, 4), sigma_upper_mpa=round(hi, 4), limit_mpa=lim,
                        axial_alone_exceeds=axial > lim, both_axis_screens_exceed=lo > lim,
                        either_axis_screen_exceeds=hi > lim, concurrent_case_screen=concurrent,
                        boundary_required=None))
    return res


def summary(rows):
    out = {}
    for key in sorted({r["pier"] for r in rows}):
        group = [r for r in rows if r["pier"] == key]
        out[key] = dict(n_storeys=len(group),
                        axial_alone_above=[r["story"] for r in group if r["axial_alone_exceeds"]],
                        both_axis_screens_above=[r["story"] for r in group if r["both_axis_screens_exceed"]],
                        n_either_axis_above=sum(r["either_axis_screen_exceeds"] for r in group))
    return out


ASSUMPTIONS = ("Piers ordered by centroid X. Lowest-storey thin-wall section repeated over height. "
               "Local axes, corner overlaps, effective section and gross elastic case provenance require review. "
               "Lower and upper are sorted axis screens of independent maxima, not physical stress bounds. "
               "Confirm concurrent actions and the 0.15 fck continuation rule before adopting boundary extents.")


def main(argv=None):
    from components.model.input_identity import input_identity, verify_expected_outrigger_storeys
    from components.shared.file_hashing import sha256_file
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("pier_xlsx", type=Path)
    p.add_argument("--model-json", type=Path, required=True)
    p.add_argument("--expect-outrigger-storey", type=int, nargs="+", required=True)
    p.add_argument("--lintels", type=Path, default=ROOT / "engineering/model_candidates/lintel_wall_objects.json")
    p.add_argument("--out-json", type=Path, required=True)
    p.add_argument("--fck", type=float, required=True, help="Verified characteristic strength in MPa")
    p.add_argument("--concurrent-case", action="append", default=[],
                   help="Exact signed linear gross gravity + earthquake combination. Repeat per case.")
    a = p.parse_args(argv)
    paths = [a.pier_xlsx, a.model_json, a.lintels]
    hashes = [sha256_file(path) for path in paths]
    raw = a.model_json.read_bytes()
    case = verify_expected_outrigger_storeys(input_identity(json.loads(raw)), a.expect_outrigger_storey)
    ids = {str(o["id"]) for o in json.loads(a.lintels.read_text(encoding="utf-8"))["objects"]}
    sec = pier_sections(a.model_json, ids)
    env = read_envelope(a.pier_xlsx, concurrent_cases=a.concurrent_case)
    if set(sec) != {pier for _, pier in env}:
        raise ValueError("Pier labels differ from the model")
    rows = boundary_check(env, sec, fck_mpa=a.fck)
    if hashes != [sha256_file(path) for path in paths] or hashlib.sha256(raw).hexdigest() != hashes[1]:
        raise ValueError("Pier source changed during review")
    result = dict(input_identity=case, model_data_sha256=hashes[1], source_workbook_sha256=hashes[0],
                  lintel_register_sha256=hashes[2], fck_mpa=a.fck, sections=sec, summary=summary(rows), rows=rows,
                  assumptions=ASSUMPTIONS, status="GROSS_SECTION_SCREENING_NOT_ACCEPTANCE")
    with a.out_json.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=1, allow_nan=False)
    print(json.dumps(result["summary"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
