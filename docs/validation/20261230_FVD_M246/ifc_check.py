"""Read-only T1 common geometry, device and Studio cross-check. Run in the source checkout.

[REF docs/source/docs/validation/20261230_FVD_M246/ifc_check.py.md]
"""
from collections import Counter
from importlib import import_module
import math
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
step = import_module("docs.validation.20261230_OUTRIGGER_BEAMS.verify_revit")
read, sha = step.read, step.sha
EXPECTED = {"M2": (0, 20), "M4": (36, 20), "M6": (72, 40)}
PLATE = [55] * 5 + [36] * 20
LAW = dict(Cd=5200, alpha=.4, K=362478.46104403114)


def _index(items, key):
    by_id = {r[key]: r for r in items}
    assert len(items) == len(by_id), f"Duplicate {key}"
    return by_id


def _prepared(common, layout, identity):
    """Link all currently prepared windows to one common design and device schedule."""
    bars = common / "Bars" / layout / "Verified.json"
    setup = common / "Setup.json"
    assert read(setup)["cases"][layout] == identity
    assert all(read(bars)[key] == val for key, val in identity.items())
    prepared = sorted((common / "Prepared").glob(f"OutriggerBeamsT1_{layout}_*/Identity.json"))
    assert prepared, layout
    devices = None
    for path in prepared:
        job = read(path)
        key = job["job"]
        assert key["id"] == path.parent.name and key["layout"] == layout
        assert key["plate_schedule_mm"] == PLATE and all(key[k] == v for k, v in identity.items())
        assert (job["bars_sha256"], job["setup_sha256"]) == (sha(bars), sha(setup))
        fvd = job["config"]["supplemental_fvd"]
        assert fvd["host_policy"] == "REPLACE"
        current = _index(fvd["devices"], "source_frame")
        assert devices is None or current == devices, path
        devices = current
    assert len(devices) == EXPECTED[layout][1]
    assert Counter(d["storey"] for d in devices.values()) == ({13: 20, 25: 20} if layout == "M6" else {13: 20})
    assert all(d["parameters"] == LAW and d["cd_factor"] == 1 for d in devices.values())
    return devices, len(prepared)


def _studio(directory, layout, identity, devices, braces, nodes, card, walls, edition):
    """Check actual project elements. Tcl uses mm, OpenSeesPy uses m."""
    tcl = edition == "Tcl"
    scale = 1000 if tcl else 1
    key = "tag" if tcl else "id"
    stem = directory / f"Beam_{layout}_{edition}"
    path = stem.with_suffix(".ospj" if tcl else ".osmodel")
    receipt = read(stem.with_suffix(".materials.json"))
    digest = sha(path)
    assert receipt["studio_project_sha256"] == digest
    assert receipt["model_sha256"] == identity["model_sha256"]
    assert receipt["linked_config_sha256"] == identity["config_sha256"]
    assert not receipt["fvd_override_problems"]
    assert {r["source_object"] for r in receipt["fvd_replaced_braces"]} == set(devices)
    assert len(receipt["fvd_replaced_braces"]) == len(devices)
    assignments = _index(receipt["element_assignments"], "studio_element")
    assert Counter(a["selection_group"] for a in assignments.values()) == Counter(receipt["member_group_counts"])
    project = read(path)
    elements = _index(project["elements"], key)
    assert assignments.keys() == elements.keys()
    joints = _index(project["nodes"], key)
    sections = _index(project["sections"], key)
    materials = _index(project["materials"], key)
    legs = {}
    mesh = {"SHEAR WALL": Counter(), "WALL STEEL PLATE": Counter()}
    for tag, a in assignments.items():
        role, source = a["source_role"], a["source_object"]
        el = elements[tag]
        if role in ("BEAM", "COLUMN", "COUPLING BEAM"):
            if role == "BEAM":
                b, h = (card[f"beam_{dim}_mm"][source] / 1000 for dim in ("widths", "depths"))
            else:
                b, h = (1.3, 1.3) if role == "COLUMN" else (.6, 1.5)
            section = sections[el["sec" if tcl else "section_id"]]
            assert math.isclose(section["A"], b * h * scale**2)
        elif role in ("SHEAR WALL", "WALL STEEL PLATE"):
            net, plate = walls[source]
            mesh[role][source, tuple(el["nodes"])] += 1
            actual = el["thickness"] if tcl else sections[el["section_id"]]["h"]
            assert math.isclose(actual, (net if role == "SHEAR WALL" else plate) * scale)
        elif role in ("BRACE", "FVD"):
            assert source not in legs
            legs[source] = tag
            if role == "FVD":
                d = devices[source]
                assert tag == d["tag"] and el["nodes"] == [d["node_i"], d["node_j"]]
                if tcl:
                    m = el["device"]
                    assert el["kind"] == "damper" and m["type"] == "damper_viscous" and m["direction"] == 1
                    cd, stiffness, gap = m["cd"], m["k_el"], m["gap"]
                else:
                    material, = el["material_ids"]
                    m = materials[material]
                    assert el["type"] == "TwoNodeLink" and m["type"] == "ViscousDamper" and el["dirs"] == [1]
                    cd, stiffness, gap = m["Cd"], m["K_el"], m["LGap"]
                assert m["alpha"] == LAW["alpha"] and gap == 0
                assert math.isclose(cd * scale**m["alpha"], LAW["Cd"]) and math.isclose(stiffness * scale, LAW["K"])
            else:
                assert source in braces and el["nodes"] == braces[source]
                area = sections[el["sec"]]["A"] if tcl else el["area"]
                assert math.isclose(area, math.pi * .02 * (.4064 - .02) * scale**2)
            for node in el["nodes"]:
                xyz = [joints[node][axis] for axis in "xyz"] if tcl else joints[node]["coords"]
                assert step.same([x / scale for x in xyz], nodes[str(node)])
    assert legs.keys() == devices.keys() | braces.keys()
    assert mesh["SHEAR WALL"] == mesh["WALL STEEL PLATE"]
    assert {k[0] for k in mesh["SHEAR WALL"]} == walls.keys()
    return legs, digest


def _layout(trial, layout, all_guids, archive):
    case = trial / "Cases" / layout
    receipt = read(trial / "Revit" / f"{layout}.json")
    model = case / "OpenSees_Complete_Model_Data_V118.json"
    config = case / "OpenSees_Complete_Model_Config_V118.json"
    identity = dict(model_sha256=sha(model), config_sha256=sha(config))
    assert all(receipt[k] == v for k, v in identity.items())
    card = read(config)
    assert card["core_trial"]["plate_schedule_mm"] == PLATE
    devices, count = _prepared(trial / "Nonlinear_M0_M6", layout, identity)
    path = trial / "Revit" / f"T1_{layout}.ifc"
    assert receipt["file"] == path.name and sha(path) == receipt["sha256"]
    assert archive.read(path.name) == path.read_bytes()
    assert archive.read(f"{layout}.json") == path.with_name(layout + ".json").read_bytes()
    solids = step.decode(path)
    guids = {row[0] for row in solids.values()}
    assert len(guids) == len(solids) and guids.isdisjoint(all_guids)
    all_guids.update(guids)
    counts = Counter(v[1] for v in solids.values())
    steel, dampers = EXPECTED[layout]
    assert counts == Counter(step.r.FIXED_COUNTS, BRACE=steel, FVD=dampers)
    payload = read(model)
    assert payload["config_sha256"] == identity["config_sha256"]
    nodes = payload["nodes"]
    frames = _index([f for f in payload["frames"] if f["category"] == "BRACE"], "object")
    braces = {k: f["nodes"] for k, f in frames.items() if k not in devices}
    assert frames.keys() == devices.keys() | braces.keys() and len(braces) == steel
    assert all(frames[k]["properties"]["round_m"] == [.4064, .02] for k in braces)
    walls = {}
    for shell in payload["shells"]:
        # The 200 unplated header shells are replaced by coupling beams in Studio.
        if shell["category"] == "SHEAR WALL" and "steel_plate_m" in shell["properties"]:
            prop = shell["properties"]
            plate = prop["steel_plate_m"]
            assert prop["thickness"] == .6 and plate in (.055, .036)
            assert walls.setdefault(shell["object"], (.6 - plate, plate)) == (.6 - plate, plate)
    args = trial / "Studios", layout, identity, devices, braces, nodes, card, walls
    tags, tcl = _studio(*args, "Tcl")
    py_tags, py = _studio(*args, "OpenSeesPy")
    assert tags == py_tags
    native = SimpleNamespace(root=case, model_sha256=identity["model_sha256"], payload=payload)
    results, receivers, piers = [], Counter(), {}
    for thickness in (.055, .036):
        for part in step.r.members(native, layout={"legs": dampers}, plate=thickness, storey_height_m=step.ag.LEVELS):
            if PLATE[part.level - 1] != round(1000 * thickness):
                continue
            kind, source = part.kind, part.source
            name = kind + "-" + source
            if kind == "PLATE":
                piers[source] = step.ag._panels(part)["object_id"]
            if kind in ("PLATE", "WALL"):
                name = ("P-" if kind == "PLATE" else "W-") + piers[source]
            if kind == "COUPLING":
                name = "COUPLING-" + step.ag._panels(part)["object_id"]
            guid, category, level_z, shapes = solids.pop(name)
            assert kind == category and math.isclose(level_z, sum(step.ag.LEVELS[:part.level-1]), abs_tol=1e-7)
            for actual, target in zip(shapes, part.bodies, strict=True):
                assert all(step.same(getattr(actual, k), getattr(target, k)) for k in ("centre", "size", "along", "across")), name
                assert actual.tube_wall == target.tube_wall, name
            if kind == "BEAM" and step.same((min(shapes[0].size[:2]), shapes[0].size[2]), (.95, 1.15)):
                receivers[part.level] += 1
            if kind not in ("BRACE", "FVD"):
                continue
            shape, = shapes
            device = kind == "FVD"
            if device:
                d = devices[source]
                ends = [d["node_i"], d["node_j"]]
                assert d["storey"] == part.level
            else:
                ends = braces[source]
            axis = [nodes[str(i)] for i in ends]
            assert step.same(shape.centre, [sum(pair) / 2 for pair in zip(*axis, strict=True)])
            assert math.isclose(shape.size[2], math.dist(*axis), abs_tol=1e-7)
            results.append(dict(
                layout=layout, storey=part.level, kind=kind, source_frame=source, ifc_guid=guid,
                studio_element=tags[source], node_i=ends[0], node_j=ends[1], axis_length_m=shape.size[2],
                Cd=LAW["Cd"] if device else "", alpha=LAW["alpha"] if device else "",
                K_kN_m=LAW["K"] if device else "", CHS_OD_mm="" if device else 406.4,
                CHS_wall_mm="" if device else 20, T1_beams=counts["BEAM"], T1_columns=counts["COLUMN"],
                T1_walls=counts["WALL"], T1_plates=counts["PLATE"], T1_coupling=counts["COUPLING"],
                T1_braces=steel, T1_FVD=dampers, prepared_windows=count, model_sha256=identity["model_sha256"],
                ifc_sha256=receipt["sha256"], tcl_sha256=tcl, py_sha256=py,
            ))
    assert not solids and len(results) == steel + dampers and receivers == {13: 28, 25: 28}
    return results


def check(out: Path):
    """Return one row per installed brace or damper. Any inconsistent assignment aborts the audit.

    [REF docs/validation/20261230_OUTRIGGER_BEAMS/verify_revit.py]
    """
    trial = Path(out).resolve() / "OutriggerBeams/T1"
    seen, rows = set(), []
    with ZipFile(Path(step.__file__).with_name("Trial1_IFC.zip")) as archive:
        assert len(archive.namelist()) == len(set(archive.namelist())) == 14
        for layout in EXPECTED:
            rows.extend(_layout(trial, layout, seen, archive))
    return rows


if __name__ == "__main__":
    import csv
    rows = check(Path(sys.argv[1]))
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
