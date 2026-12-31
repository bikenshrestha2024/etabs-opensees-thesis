"""Linear check of layout M5 with stiffer steel braces. It rebuilds the Trial 3 model from an archived one, because the original stays on the workstation.

    python -B docs/validation/20261231_STIFFER_BRACES/stiffer_braces.py build <empty folder>
    python -B docs/validation/20261231_STIFFER_BRACES/stiffer_braces.py run <folder> <factor> forces period members
    python -B docs/validation/20261231_STIFFER_BRACES/stiffer_braces.py run <folder> <factor> drift          (about 12 minutes)
    python -B docs/validation/20261231_STIFFER_BRACES/stiffer_braces.py compare <folder>                            (after factors 1 and 1.35)

``factor`` multiplies the axial stiffness of the 112 braces. Weight, mass and every other member stay as they are. ULS only, no time history.
[REF NBC105-2025 5.1, 6 and 7, printed pp. 28-41; README.md beside this file]
"""
import collections
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import shutil
import sys
import zipfile

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(HERE.parent / "20261230_FINAL_SIZES"), str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
ARCHIVE, PARENT = HERE.parent / "20261230_REVIEW46/Pair46_Models.zip", "6561ad2e0f65901eee4528fa199710d2bff5bd874829d5d8ee0f1d311d1943c2"
MODEL, CONFIG, WEIGHTS = "OpenSees_Complete_Model_Data_V118.json", "OpenSees_Complete_Model_Config_V118.json", "NBC105_ESM_Story_Weights_Assembled_V118.csv"
TABLES, TOTAL_KN = HERE.parent / "20261230_FINAL_SIZES/Tables", 354137.32048771856          # published dead plus live load of M5
# An older export of the same ETABS building with the same node, frame and area names. It only feeds the input checks of the builder.
EXPORT = ("OpenSees_Load_Conversion_Audit.json", "OpenSees_Source_Model_Metadata_V118.json", "OpenSees_Element_Connectivity.json")
SITE = dict(soil="C", Z=.35, I=1., rmu=3.5, omegau=1.4, omegas=1.2)
BRACE_M2, STEEL = .024278228026941916, 2e8


def torsion(b, h):
    """Torsion constant of a rectangle, as in the assembly."""
    a, c = max(b, h), min(b, h)
    return a * c ** 3 * (1 / 3 - .21 * (c / a) * (1 - c ** 4 / (12 * a ** 4)))


def masses(data, cfg):
    from components.nbc105.constants import GRAVITY_M_S2

    out = dict.fromkeys(data["nodes"], 0.)
    for pattern, rows in data["unfactored_patterns"].items():
        for node, v in rows.items():
            out[node] -= v[2] * cfg["mass_factors"][pattern] / GRAVITY_M_S2
    return out


def resize(data, cfg):
    """Give the beams the sizes of Trial 3 and change their weight with them. The clear lengths stay."""
    from build_sizes import STUDY, size_at

    sizes, ratio, extra = {}, {}, collections.defaultdict(float)
    for f in data["frames"]:
        if f["category"] != "BEAM":
            continue
        name, now = str(f["object"]), (round(1e3 * f["physical_width_m"]), round(1e3 * f["physical_depth_m"]))
        new = size_at(float(data["nodes"][str(f["nodes"][0])][2]), now)
        assert sizes.setdefault(name, new) == new
        w, h = new[0] / 1000, new[1] / 1000
        ratio[name] = w * h / f["properties"]["A"]
        if new != now:
            f["properties"].update(section="Beam {}*{}".format(*new), A=w * h, Iy=w * h ** 3 / 12, Iz=h * w ** 3 / 12, J=torsion(w, h))
            f.update(physical_width_m=w, physical_depth_m=h)
            cfg["beam_widths_mm"][name], cfg["beam_depths_mm"][name] = new
            cfg["frame_property_overrides"][name] = dict(assigned_section="Beam {}*{}".format(*new), width_m=w, depth_m=h)
    for r in data["load_provenance"]:
        if r["component"] == "self_weight_beam" and ratio[r["source"].split(":")[1]] != 1:
            k = ratio[r["source"].split(":")[1]]
            extra[str(r["node"])] += r["downward_kN"] * (k - 1)
            r["downward_kN"] *= k
    for table in ("gravity", "unfactored_patterns"):
        for node, kN in extra.items():
            data[table]["Self Weight"][node][2] -= kN
    data["gravity_by_pattern_kN"]["Self Weight"] += sum(extra.values())
    data["total_downward_load_kN"] += sum(extra.values())
    data["nodal_mass"] = masses(data, cfg)
    cfg["member_scope"].update(study=STUDY, parent=PARENT, status="REBUILT from an archived model for one linear comparison. Not the original file.")


def build(folder):
    from components.modal.storey_mass_convention import storey_index_lookup
    from components.model import common_sections
    from components.model.input_identity import geometry_sha256, input_identity

    case = folder / "M5"
    case.mkdir(parents=True)
    with zipfile.ZipFile(ARCHIVE) as z:
        raw, cfg = z.read("A/" + MODEL), json.loads(z.read("A/" + CONFIG))
    assert hashlib.sha256(raw).hexdigest() == PARENT
    data = json.loads(raw)
    assert all(math.isclose(m, data["nodal_mass"][n], abs_tol=1e-9) for n, m in masses(data, cfg).items())       # the mass rule is the one of the assembly
    resize(data, cfg)
    total = -sum(v[2] for rows in data["unfactored_patterns"].values() for v in rows.values())
    assert math.isclose(total, TOTAL_KN, abs_tol=1e-3), total
    text = (json.dumps(cfg, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    (case / CONFIG).write_bytes(text)
    data["config_sha256"] = hashlib.sha256(text).hexdigest()
    (case / MODEL).write_text(json.dumps(data), "utf8")
    groups = sorted(data["diaphragms"], key=lambda g: g["master_xyz"][2])
    floor = storey_index_lookup([g["master_xyz"][2] for g in groups])
    rows = [dict(story_number=i, story_name=f"Storey_{i}", height_m=g["master_xyz"][2] - data["base_z_m"], master_node_tag=g["master_tag"], dead_load_kN=0., storage_live_load_kN=0.,
                 other_live_load_kN=0., roof_live_load_kN_ignored=0.) for i, g in enumerate(groups, 1)]
    column = {"Live": "other_live_load_kN", "Roof Live": "roof_live_load_kN_ignored"}
    for pattern, nodes in data["unfactored_patterns"].items():
        for n, v in nodes.items():
            if not all(data["supports"].get(n, [0] * 6)[:2]):
                rows[floor(data["nodes"][n][2])][column.get(pattern, "dead_load_kN")] -= v[2]
    with (case / WEIGHTS).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for name in EXPORT:
        shutil.copyfile(ROOT / "Saved_Project_V156" / name, case / name)
    write = lambda name, value: (case / name).write_text(json.dumps(value), "utf8")
    write("OpenSees_Complete_Export_Report_V118.json", dict(version=118, scope=cfg["member_scope"]["status"], assembly_errors=[], elastic_assembled=True, input_identity=input_identity(data), model_geometry_sha256=geometry_sha256(data)))
    write("Outrigger_Layout.json", dict(cfg["outrigger_layout"], model_sha256=hashlib.sha256((case / MODEL).read_bytes()).hexdigest()))
    found = common_sections.case_differences(case)
    if found:
        raise SystemExit(f"The rebuilt model is not Trial 3: {found}")
    print(f"Built. Load {total:,.4f} kN as published. The size check finds no difference from Trial 3.")


def stiffen(factor):
    """Multiply the axial stiffness of every elastic brace that OpenSees gets. Returns the list of their tags."""
    import openseespy.opensees as ops

    plain, seen = ops.element, []

    def element(kind, tag, *a):
        if kind == "elasticBeamColumn" and math.isclose(a[2], BRACE_M2, rel_tol=1e-9) and a[3] == STEEL:
            a = (*a[:2], a[2] * factor, *a[3:])
            seen.append(tag)
        return plain(kind, tag, *a)

    ops.element = element
    return seen


def module(name, *args):
    sys.argv = [name, *map(str, args)]
    try:
        runpy.run_module(name, run_name="__main__")
    except SystemExit as end:                      # these programs end with an exit code
        if end.code:
            raise


def period(case, out):
    """First periods after seismic gravity with P-Delta."""
    import openseespy.opensees as ops
    from components.model.assembly import build_complete_model
    from components.shared.eigen_solver import solve_eigen

    os.environ.update(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED", OPENSEES_GRAVITY_GUI_MODE="")
    copy = shutil.copytree(case, out / "period_case", ignore=shutil.ignore_patterns("0*"))                # the gravity stage writes into its folder
    build_complete_model(copy, mode="elastic", preload=True, limit_state="ULS")
    values = [2 * math.pi / math.sqrt(v) for v in solve_eigen(ops, 6)]
    (out / "Periods.json").write_text(json.dumps(values), "utf8")
    print("PERIODS", *(f"{v:.5f}" for v in values))


def members(case, out):
    """Largest use of every kind of member with the installed bars, by the functions that checked Trial 3."""
    import check_trials as ct
    from components.nbc105 import reinforcement_design as rd

    payload, sha = json.loads((case / MODEL).read_bytes()), hashlib.sha256((case / MODEL).read_bytes()).hexdigest()
    actions, place, _ = rd.gather(payload, sha, rd.design_folders(case, sha), frame_alone=case)
    actions.pulls, actions.adjacent = rd.brace_pulls(payload, place, residual=ct.SHARE), {}
    beams, apex = rd.design_beams(payload, actions, place), set(actions.pulls)
    rows = lambda name: list(csv.DictReader((TABLES / name).open(encoding="utf-8-sig", newline="")))
    sections, levels, cages = {r["id"]: r for r in rows("Sections.csv")}, sorted(g["master_xyz"][2] for g in payload["diaphragms"]), []
    for r in rows("Map.csv"):
        if r["kind"] == "COLUMN":
            s, (i,) = sections[r["matched_id"]], json.loads(r["indices"])
            x, y, top = payload["nodes"][str(payload["frames"][i]["nodes"][1])]
            cages.append(dict(column=r["member"], storey=1 + min(range(25), key=lambda k: abs(levels[k] - top)), segment=i, cage=s["id"], x_m=x, y_m=y, size_mm=float(s["width_mm"]), steel_mm2=float(s["As_mm2"]),
                              section_bar_centres_mm=[(a, b, math.sqrt(4 * area / math.pi)) for a, b, area in json.loads(s["fibres_y_z_mm_area_mm2"])],
                              hoops=dict(hoop_mm=float(s["link_mm"]), spacing_mm=float(s["pitch_mm"]), legs=int(float(s["legs_y"])))))
    bars = json.loads((TABLES / "WallAndHeader.json").read_bytes())
    if ct.resized(beams, TABLES):
        raise SystemExit("The bar tables belong to other beam sizes.")
    found = dict(beams=ct.held_beams(payload, actions, place, beams, set(), apex, TABLES), columns=ct.held_columns(payload, actions, place, cages),
                 joints=[ct.joint_result(j) for j in ct.installed_joints(payload, actions, place, ct.installed_ends(payload, beams, apex, TABLES), cages)],
                 walls=ct.held_walls(actions, {w["pier"]: w for w in bars["walls"]}), coupling_beams=ct.held_coupling_beams(actions, {r["beam"]: r for r in bars["coupling_beams"]}),
                 braces=rd.design_braces(payload, actions, place))
    (out / "Members.json").write_text(json.dumps(found, default=str), "utf8")
    for kind, checked in found.items():
        print("USE", kind, len(checked), round(max(float(r.get("use") or r.get("governing_use") or 0) for r in checked), 5), "over:", sum(bool(r.get("reason")) for r in checked))


def run(folder, factor, parts):
    out = folder / f"Braces_{factor:g}"
    case, site = out / "M5", out / "Site.json"
    if not case.is_dir():
        shutil.copytree(folder / "M5", case)
    site.write_text(json.dumps(SITE), "utf8")
    seen = stiffen(factor)
    for part in parts:
        if part == "forces":
            module("components.nbc105.linear_foundation_combinations", case, out / "Forces", "--publish", "--state", "ULS", "--site", site)
        elif part == "drift":
            module("components.nbc105.esm_drift_pdelta", case, out / "Drift", "--state", "ULS", "--site", site)
        else:
            dict(period=period, members=members)[part](case, out)
    if len(set(seen)) not in (0, 112):
        raise SystemExit(f"{len(set(seen))} braces instead of 112")


def results(folder, factor):
    """Response, brace forces and largest uses of one run."""
    from components.sections.brace_lot_plan import classify_model_brace_roles

    out, force = folder / f"Braces_{factor:g}", collections.defaultdict(float)
    found, drift = json.loads((out / "Members.json").read_bytes()), json.loads((out / "Drift/ESM_Drift_and_PDelta.json").read_bytes())
    role = classify_model_brace_roles(json.loads((out / "M5" / MODEL).read_bytes()))
    for file in (out / "Forces/ESM").glob("*/Native_Member_Actions.csv"):
        with file.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["category"] == "BRACE":
                    force[role[r["object"]]["role"]] = max(force[role[r["object"]]["role"]], abs(float(r["P_kN"])))
    axes, use = drift["esm_axes"], lambda r: float(r.get("use") or r.get("governing_use") or 0)
    return {"First period (s)": json.loads((out / "Periods.json").read_bytes())[0], **{f"Rayleigh period {a} (s)": axes[a]["rayleigh_s"] for a in "XY"}, **{f"Base shear {a} (kN)": axes[a]["base_shear_kN"] for a in "XY"},
            **{f"Drift ULS {a} (%)": 100 * drift["summary"][a]["design_drift"] for a in "XY"},
            **{f"Largest force, {name} (kN)": force[kind] for kind, name in (("CO", "outrigger braces"), ("BT", "belt braces"), ("CT", "cap truss braces"))},
            **{f"Largest use, {kind.replace('_', ' ')}": max(map(use, rows)) for kind, rows in found.items()}, "Members over the limit": sum(bool(r.get("reason")) for rows in found.values() for r in rows)}


def compare(folder):
    """Results.csv beside this file: the published values of M5, the rebuilt model as it is, and the one with stiffer braces."""
    with (ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_SIZES/Layouts.csv").open(encoding="utf-8-sig", newline="") as f:
        m5 = next(r for r in csv.DictReader(f) if r["layout"] == "M5")
    old = {"First period (s)": "T1_s", "Rayleigh period X (s)": "rayleigh_X", "Rayleigh period Y (s)": "rayleigh_Y", "Base shear X (kN)": "esm_X", "Base shear Y (kN)": "esm_Y", "Members over the limit": "over",
           **{f"Largest use, {k.replace('_', ' ')}": k for k in ("beams", "columns", "joints", "walls", "braces")}, "Largest use, coupling beams": "coupling"}
    now, stiff = results(folder, 1.), results(folder, 1.35)
    with (HERE / "Results.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["quantity", "published_T3", "rebuilt_as_is", "braces_1.35", "change_percent"])
        for k in now:
            shown = 100 * float(m5["drift_uls"]) if k == "Drift ULS Y (%)" else float(m5[old[k]]) if k in old else ""
            row = [k, shown, now[k], stiff[k], 100 * (stiff[k] / now[k] - 1) if now[k] else 0.]
            w.writerow([v if isinstance(v, str) else f"{v:.6g}" if i == 4 else f"{v:.10g}" for i, v in enumerate(row)])
            print(*row)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(Path(sys.argv[2]).resolve())
    elif sys.argv[1] == "compare":
        compare(Path(sys.argv[2]).resolve())
    else:
        run(Path(sys.argv[2]).resolve(), float(sys.argv[3]), sys.argv[4:])
