"""Review 51. Read frozen M2/M4/M6 Trial 1 assignments and completed results only.

python -B docs/validation/20261230_REVIEW51/schedule.py ../outputs/Study51
[REF docs/source/docs/validation/20261230_REVIEW51/schedule.py.md]
"""

import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Enable assertions")

ROOT = Path(__file__).resolve().parents[3]
TRIAL = ROOT.parent / "outputs/OutriggerBeams/T1"
CM = TRIAL / "Nonlinear_M0_M6"
REPORTS = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
PINS = {
    "M2": "01e6d0baa0d816c9273b97c711eaf964600622c5007e4f033e5cb0fdb2a9c443",
    "M4": "139f7c85692fe762dc7f24889e82300a766a13537c8e7472a06dcd7e03fcf43b",
    "M6": "0e3fa8e41964a787781fe8a1f83fe37c46e1bb51df4f165e4e013f9fe6742dfe",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path, pin=None):
    if pin:
        assert sha(path) == pin, path.name
    return json.loads(path.read_bytes())


def rows(name, layout=None):
    with (REPORTS / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return [r for r in csv.DictReader(stream, strict=True) if layout is None or r["layout"] == layout]


def interfaces(m, job, hosts, kept):
    receipt = read(TRIAL / "Revit" / (m + ".json"))
    assert receipt["model_sha256"] == job["model_sha256"] and receipt["config_sha256"] == job["config_sha256"]
    file = TRIAL / "Revit" / receipt["file"]
    with ZipFile(ROOT / "docs/validation/20261230_OUTRIGGER_BEAMS/Trial1_IFC.zip") as archive:
        assert sha(file) == receipt["sha256"] and file.read_bytes() == archive.read(file.name)
    info = {
        "layout": m,
        "prepared_sha256": PINS[m],
        "model_sha256": job["model_sha256"],
        "config_sha256": job["config_sha256"],
        "ifc_sha256": receipt["sha256"],
    }
    counts = []
    for lang, extension in [("Tcl", ".ospj"), ("OpenSeesPy", ".osmodel")]:
        stem = TRIAL / "Studios" / f"Beam_{m}_{lang}"
        manifest = read(stem.with_suffix(".materials.json"))
        assert manifest["model_sha256"] == job["model_sha256"]
        assert manifest["linked_config_sha256"] == job["config_sha256"]
        assert sha(stem.with_suffix(extension)) == manifest["studio_project_sha256"]
        assert not manifest["fvd_override_problems"]
        assert {r["source_object"] for r in manifest["fvd_replaced_braces"]} == hosts
        assert len(manifest["physical_support_tags"]) == 32
        assert len(manifest["omitted_source_wall_mesh_restraint_tags"]) == 44
        groups = manifest["member_group_counts"]
        assert [
            sum(v for k, v in groups.items() if k.startswith(prefix))
            for prefix in ("01 Beams", "02 Columns", "04 Braces", "05 FVD")
        ] == [3300, 450, len(kept), len(hosts)]
        counts.append(groups)
        info[lang + "_sha256"] = manifest["studio_project_sha256"]
    assert counts[0] == counts[1]
    return dict(
        info,
        physical_supports=32,
        mesh_restraints=44,
        braces=len(kept),
        devices=len(hosts),
        scope="Studio hashes and assignments, IFC identical to archived model. Geometry exchange only.",
    )


def inventory(m, model, bars, devices, linear):
    frames = model["frames"]
    levels = sorted({model["nodes"][str(f["nodes"][1])][2] for f in frames if f["category"] == "COLUMN"})
    assert len(levels) == 25 and levels[-1] == 99.6
    groups = defaultdict(list)
    seen = set()
    beam_ids = {(r["beam"], r["zone"]): r["cage"] for r in linear["beams_present_bars"]}
    assert len(beam_ids) == 1778
    for z in bars["frame_map"]:
        sec = bars["sections"][z["matched_id"]]
        fibres = json.loads(sec["fibres_y_z_mm_area_mm2"])
        assert len(fibres) == int(sec["bars"]) and float(sec["fy_MPa"]) == 550
        assert math.isclose(sum(p[2] for p in fibres), float(sec["As_mm2"]), abs_tol=0.001)
        diameters = Counter(round(math.sqrt(4 * p[2] / math.pi)) for p in fibres)
        steel = " + ".join(f"{n}Ø{dia}" for dia, n in sorted(diameters.items()))
        links = f"Ø{float(sec['link_mm']):g}@{float(sec['pitch_mm']):g}, legs {sec['legs_y']} × {sec['legs_z']}"
        w, h = float(sec["width_mm"]), float(sec["depth_mm"])
        if z["kind"] == "BEAM":
            assert beam_ids.pop((z["member"], z["zone"])) == z["matched_id"]
        for i in z["indices"]:
            f = frames[i]
            assert i not in seen and f["category"] == z["kind"] and f["object"] == z["member"]
            assert math.isclose(1000 * f["physical_width_m"], w) and math.isclose(1000 * f["physical_depth_m"], h)
            seen.add(i)
        level = levels.index(model["nodes"][str(f["nodes"][1])][2]) + 1
        groups[z["kind"].title(), level, f"{w:g} × {h:g}", z["matched_id"], steel, links].append(
            (z["member"] + " " + z["zone"]).strip()
        )
    assert not beam_ids and seen == {i for i, x in enumerate(frames) if x["category"] in ("BEAM", "COLUMN")}
    assert len(bars["walls"]) == 225 and len(bars["coupling_beams"]) == 100
    elastic_walls = {x["pier"]: x for x in linear["walls_present_bars"]}
    changed = 0
    for r in bars["walls"]:
        level = 1 + ([0] + levels).index(r["z_m"])
        t = r["plate_mm"]
        assert t == (55 if level <= 5 else 36) and r["thickness_mm"] == 600 == r["net_mm"] + t
        web, pitch = r["web_bars"]
        hor, spacing = r["horizontal_bars"]
        previous = elastic_walls.pop(r["pier"])
        assert all(previous[k] == r[k] for k in ("plate_mm", "end_bars", "web_bars", "end_zone_mm"))
        if previous["horizontal_bars"] != r["horizontal_bars"]:
            assert level == 1 and r["length_mm"] == 2000
            assert previous["horizontal_bars"] == [20, 150] and r["horizontal_bars"] == [20, 125]
            changed += 1
        n, dia = r["end_bars"] or (0, 0)
        steel = f"Web Ø{web:g}@{pitch:g}, horizontal Ø{hor:g}@{spacing:g}, ends {n}Ø{dia:g}"
        link = r["end_hoops"]
        ties = f"Ø{link['hoop_mm']:g}@{link['spacing_mm']:g}" if link else ""
        groups["Shear wall", level, f"600 × {r['length_mm']:g}", "", steel, ties].append(r["pier"])
        groups[
            "Steel plate", level, f"{t:g} × {r['length_mm']:g}", "", f"Concrete skins {r['net_mm'] / 2:g} mm", ""
        ].append(r["pier"])
    assert not elastic_walls and changed == 4
    header = {r["beam"]: r for r in linear["coupling_beams"]}
    for r in bars["coupling_beams"]:
        h = header.pop(r["beam"])
        assert (h["thickness_m"], h["depth_m"], h["span_m"]) == (0.6, 1.5, 2.0)
        level = levels.index(round(h["z_m"] + 1.5, 4)) + 1
        n, dia = r["diagonal_bars"]
        groups[
            "Coupling beam",
            level,
            "600 × 1500",
            "",
            f"Diagonal {n}Ø{dia} at {r['diagonal_angle_deg']}°",
            str(r["diagonal_hoops_mm"]),
        ].append(r["beam"])
    assert not header
    braces = {f["object"]: f for f in frames if f["category"] == "BRACE"}
    hosts = {d["source_frame"] for d in devices}
    assert len(hosts) == len(devices) == (40 if m == "M6" else 20) and hosts <= braces.keys()
    kept = braces.keys() - hosts
    assert kept == {r["brace"] for r in linear["braces"]}
    assert len(kept) == {"M2": 0, "M4": 36, "M6": 72}[m]
    for member, f in braces.items():
        if member in hosts:
            assert f["properties"]["section"] == "400*400*20 SHS"
        else:
            assert f["properties"]["round_m"] == [0.4064, 0.02]
            level = levels.index(model["nodes"][str(f["nodes"][1])][2]) + 1
            groups["Brace", level, "CHS 406.4 × 20", "", "Fy 345 MPa", ""].append(member)
    for d in devices:
        assert d["parameters"] == {"Cd": 5200, "alpha": 0.4, "K": 362478.46104403114}
        assert d["cd_factor"] == 1 and d["storey"] in (13, 25)
        groups["FVD", d["storey"], "Cd 5200, α 0.4", "", "K 362478.461 kN/m", ""].append(
            f"{d['tag']} replaces {d['source_frame']}"
        )
    detail = [
        {
            "layout": m,
            "family": k,
            "storey": s,
            "size_mm": size,
            "cage": cage,
            "steel": barspec,
            "links": links,
            "count": len(items),
            "members": " | ".join(items),
        }
        for (k, s, size, cage, barspec, links), items in sorted(groups.items())
    ]
    return detail, interfaces(m, job=bars, hosts=hosts, kept=kept)


def checks(m, linear):
    result = []

    def add(family, source, role, check, ratio, count, above, where, case, scope):
        result.append(
            {
                "layout": m,
                "family": family,
                "source": source,
                "role": role,
                "check": check,
                "ratio": ratio,
                "count": count,
                "above": above,
                "where": where,
                "case": case,
                "scope": scope,
            }
        )

    def peak(
        family,
        kind,
        field,
        member,
        check,
        role="Screen",
        scope="49 elastic folders and frame checks where applicable",
    ):
        group = linear[kind]
        if not group:
            assert family == "Brace" and m == "M2"
            return
        p = max(group, key=lambda x: x[field])
        add(
            family,
            "Elastic",
            role,
            check,
            p[field],
            len(group),
            sum(x[field] > 1 for x in group),
            f"{p[member]} {p.get('zone', '')}".strip(),
            p.get("case", p.get("shear_case", "")),
            scope,
        )

    for family, kind, ident in [
        ("Beam", "beams_present_bars", "beam"),
        ("Column", "columns_present_bars", "column"),
        ("Brace", "braces", "brace"),
        ("Coupling beam", "coupling_beams_present_bars", "beam"),
        ("Shear wall", "walls_present_bars", "pier"),
    ]:
        peak(family, kind, "use", ident, "Project elastic use")
    for field in ("plate_use", "plate_shear_use"):
        peak(
            "Steel plate",
            "walls_present_bars",
            field,
            "pier",
            field,
            "Comparison",
            "Included in elastic wall model",
        )
    peak(
        "Coupling beam",
        "coupling_beams",
        "is_shear_use",
        "beam",
        "IS shear reference",
        "Comparison",
        "Gross depth lower bound, separate from existing diagonal strength",
    )
    joints = linear["joints"]
    assert len({(v["node"], v["direction"]) for v in joints}) == len(joints) == 900
    assert all((r["strong_column"] == "WAIVED_AT_ROOF") == r["roof"] for r in joints)
    assert sum(r["roof"] for r in joints) == 36 and all(r["joint_shear"] == "PASS" for r in joints)
    for r in joints:
        r["joint_use"] = max(
            0 if r["roof"] else r["needed"] / r["ratio"],
            r["joint_steel_needed_mm2"] / r["joint_steel_provided_mm2"],
        )
    peak(
        "Joint",
        "joints",
        "joint_use",
        "node",
        "Column strength and joint links",
        "Screen",
        "Elastic design cages. 36 roof strength waivers. Joint shear remains checked.",
    )
    (upper,) = rows("TRIAL1_M0_M6/Upper_Case", m)
    for kind, check in [("beams", "Zero residual compression"), ("columns", "2.75 sensitivity")]:
        add(
            kind[:-1].title(),
            "Upper case",
            "Sensitivity",
            check,
            upper[kind + "_use"],
            "",
            upper[kind + "_over"],
            upper["column_storeys"] if kind == "columns" else "",
            "",
            "Alternative force assumptions",
        )
    for s in rows("FVD_T1/Sizing", m):
        if float(s["Cd"]) == 5200:
            for tag, motion in [("force", "force_kN_motion"), ("travel", "piston_mm_motion")]:
                ratio = float(s[tag + "_ratio"])
                add(
                    "FVD",
                    "96-mode",
                    "Screen",
                    tag,
                    ratio,
                    1,
                    int(ratio > 1),
                    "S" + s["level"],
                    s[motion],
                    "Reduced model",
                )
    if m == "M2":
        (closed,) = rows("T1_INTERACTION/ClosedRuns", m)
        assert sha(CM / "Runs" / closed["job"] / "Finished.json") == closed["finished_sha256"]
        for r in rows("T1_INTERACTION/ClosedChecks"):
            if r["job"] == closed["job"]:
                add(
                    r["family"],
                    "NLTHA",
                    r["role"],
                    r["check"],
                    r["ratio"],
                    r["rows"],
                    r["above"],
                    " ".join(filter(None, (r["storey"], r["object"]))),
                    "Loma Prieta XY",
                    r["status"] + " · " + r["coverage"],
                )
    return result


def build():
    outputs = {"Schedule": [], "Sections": [], "Checks51": [], "Interfaces": []}
    for m, pin in PINS.items():
        prep = CM / "Prepared" / f"OutriggerBeamsT1_{m}_Kocaeli_YX_ULS_1"
        ident = read(prep / "Identity.json", pin)
        job = ident["job"]
        case = TRIAL / "Cases" / m
        model = read(case / "OpenSees_Complete_Model_Data_V118.json", job["model_sha256"])
        assert sha(case / "OpenSees_Complete_Model_Config_V118.json") == job["config_sha256"]
        pack = CM / "Bars" / m
        receipt = read(pack / "Verified.json", ident["bars_sha256"])
        bars = read(pack / "Reinforcement_Design.json", receipt["sha256"]["Reinforcement_Design.json"])
        (record,) = rows("T1_INTERACTION/ColumnEvidence", m)
        linear = read(CM / "Linear" / f"T1_{m}_AISC.json", record["linear_sha256"])
        assert linear["model_sha256"] == job["model_sha256"] == bars["model_sha256"]
        assert linear["cases"] == 49 and linear["share"] == 0.3
        devices = ident["config"]["supplemental_fvd"]
        assert devices["host_policy"] == "REPLACE"
        detail, interface = inventory(m, model, bars, devices["devices"], linear)
        outputs["Sections"].extend(detail)
        outputs["Interfaces"].append(interface)
        results = checks(m, linear)
        outputs["Checks51"].extend(results)
        for item in rows("T1_INTERACTION/Coverage", m):
            assert item["model_sha256"] == job["model_sha256"]
            family = item["family"]
            n = sum(r["count"] for r in detail if r["family"] == family)
            if family == "Joint":
                n = len(linear["joints"])
            assert int(item["elastic_count"] or n) == n
            if item["elastic_max"]:
                (check,) = [
                    x
                    for x in results
                    if x["family"] == family and x["source"] == "Elastic" and x["role"] == "Screen"
                ]
                assert math.isclose(check["ratio"], float(item["elastic_max"]), abs_tol=1e-9)
            gaps = item["gaps"]
            if family == "Shear wall":
                gaps += " Four S1 short piers use Ø20@125. Elastic cards show Ø20@150."
            if family == "Joint":
                gaps += " Design cages only. Installed joint response open."
            if family == "Coupling beam":
                gaps += " Separate IS gross shear reference above unity."
            unit = {
                "Beam": "zones",
                "Joint": "directions",
                "Shear wall": "piers",
                "Steel plate": "piers",
                "FVD": "devices",
            }.get(family, "members")
            outputs["Schedule"].append(
                dict(
                    layout=m,
                    family=family,
                    assignment=item["assignment"],
                    count=n,
                    unit=unit,
                    **{
                        key: item[key]
                        for key in (
                            "elastic_max",
                            "elastic_location",
                            "screen_max",
                            "screen_check",
                            "reference_max",
                            "reference_check",
                        )
                    },
                    closed_windows=item["nonlinear_windows"],
                    scope=item["scope"],
                    gaps=gaps.strip(),
                )
            )
    assert len(outputs["Schedule"]) == 24
    return outputs


if __name__ == "__main__":
    destination = Path(sys.argv[1]).resolve()
    data = build()
    destination.mkdir(exist_ok=True)
    for name in data:
        if (destination / (name + ".csv")).exists():
            raise FileExistsError(name)
    for name, table in data.items():
        with (destination / (name + ".csv")).open("x", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        print(name, len(table))
