"""Rebuild the frozen B21 reference geometry in an empty destination, without analysis.

Run python -B docs/validation/20261230_REVIEW52/interface52.py DEST from the repository.
Use --attach only to update the pending B21 row of the original interface inventory.
[REF docs/source/docs/validation/20261230_REVIEW52/interface52.py.md]
"""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import argparse
import csv
import importlib.util
import io
import json
import math
import os
import sys

ROOT = Path(__file__).resolve().parents[3]
B21 = ROOT.parent / "outputs/OutriggerBeams/B21"
MODEL = "5d52dca209503f73f5ff8f20e510065f00cc3ffe87cb03da9346dbb63222b8b9"
CONFIG = "bf711390a3fab04f43e93810acf04ef829ed36c5ca5b1068377a474e4a0cadbf"
ZIP = "B21_M5_Studio_Revit.zip"
INITIAL = "4428876154b947fa8ddda7b0f938429efb8318b2190d4109bfbb1b04714a5e0e"
if not __debug__:
    raise RuntimeError("Assertions required")


def digest(data):
    return sha256(data).hexdigest()


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True).encode("utf8")


def frozen_case():
    """Bind the same geometry, configuration, receipt and section schedule used by the closed run."""
    folder = B21 / "Nonlinear/Runs/OutriggerBeamsB21_M5_Gorkha_XY_ULS_1"
    identity = (folder / "Identity.json").read_bytes()
    end = (folder / "Finished.json").read_bytes()
    assert digest(identity) == "491554e12702f4e7b0484351ef4a05695126ebd33450f743a5be02dc70b10ad0"
    assert digest(end) == "9670b0851d72da87b527358b6d0c2e43bbd919fd1878d81d09139eee27f031ce"
    assert json.loads(end)["cuts"]["states"] == 3128
    binding = json.loads(identity)["binding"]
    assert binding["model_sha256"] == MODEL and binding["config_sha256"] == CONFIG
    sys.path.insert(0, str(ROOT))
    os.environ["OPENSEES_LINTEL_FY_MPA"] = "550"
    import components.model as package

    # The shared Studio writer imports the active study's tables. Pin the B21 copy for this process.
    name = "components.model.common_sections"
    source = B21 / "Engine/components/model/common_sections.py"
    assert digest(source.read_bytes()) == "7497a209fce577dbab346f03282ddde886101b4656c98b387e7776088095db9e"
    spec = importlib.util.spec_from_file_location(name, source)
    package.common_sections = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package.common_sections)
    from components.ui.opensees_studio_case import load_case

    case = load_case(B21 / "Cases/M5")
    assert case.model_sha256 == MODEL and case.config_sha256 == CONFIG
    return case


def revit(case, folder, files, row):
    """Use native M5 solids including all CHS wall thicknesses. Validate the written STEP profiles."""
    from components.ui import r90_revit as r, assignment_geometry as ag
    from tools.preview50_wall import trial_ifc

    checker = ROOT / "docs/validation/20261230_OUTRIGGER_BEAMS/verify_revit.py"
    spec = importlib.util.spec_from_file_location("readback", checker)
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    model = trial_ifc._model({"r": r, "LEVELS": ag.LEVELS}, "B21_M5", 1798632000)
    stack = json.loads(case.config_path.read_bytes())["core_trial"]["plate_schedule_mm"]
    assert stack == [55]*5 + [36]*20
    members, piers, beams = {}, {}, {}
    for thick in (55, 36):
        for part in r.members(case, layout={"legs": 0}, plate=thick/1000, storey_height_m=ag.LEVELS):
            if stack[part.level-1] != thick:
                continue
            if part.kind == "PLATE":
                piers[part.source] = ag._panels(part)["object_id"]
            if part.kind in ("WALL", "PLATE"):
                key = ("W-" if part.kind == "WALL" else "P-") + piers[part.source]
            elif part.kind == "COUPLING":
                key = "COUPLING-" + ag._panels(part)["object_id"]
            else:
                key = part.kind + "-" + part.source
            assert key not in members
            members[key] = replace(part, key=key)
            guid = model.add(members[key])
            if part.kind == "BEAM":
                x, y, z = part.bodies[0].size
                beams[key] = dict(b_mm=round(min(x,y)*1000), h_mm=round(z*1000),
                                  storey=part.level, level_m=model.level_z[part.level], global_id=guid)
    expected = Counter(r.FIXED_COUNTS, BRACE=112, FVD=0)
    text = trial_ifc._finish(model)
    ids = trial_ifc._verify(text, beams, model, expected)
    assert len(ids) == 2212 and len(beams) == 750 and len(piers) == 225
    path = folder / "B21_M5.ifc"
    with path.open("xb") as stream:
        stream.write(text.encode("utf8"))
    decoded = check.decode(path)
    assert decoded.keys() == members.keys()
    for key, part in members.items():
        guid, kind, base, solids = decoded[key]
        assert guid == r.guid(model.layout + "/" + key) and kind == part.kind
        assert math.isclose(base, sum(ag.LEVELS[:part.level-1]), abs_tol=1e-7)
        for x, y in zip(solids, part.bodies, strict=True):
            assert all(check.same(getattr(x,k), getattr(y,k)) for k in ("centre","size","along","across"))
            assert x.tube_wall == y.tube_wall
            if kind == "BRACE":
                assert x.tube_wall == .021 and x.size[0] == .4064
    files[path.name] = path.read_bytes()
    row.update(ifc_file=path.name, ifc_sha256=digest(files[path.name]), ifc_products=len(ids))


def studios(case, folder, files, row):
    """Write only review projects and their manifests into the archive. Validate both unit systems."""
    from components.ui.opensees_studio_project import write_case_project

    note = "M5 B21 geometry only. CHS 406.4 x 21 mm. No FVD. Use the frozen native model for analysis."
    signatures = []
    for lang, ext in (("Tcl", ".ospj"), ("OpenSeesPy", ".osmodel")):
        tcl = lang == "Tcl"
        project = write_case_project(case, ext, output_dir=folder, project_name="B21_M5_"+lang, line_review=True)
        manifest = project.with_suffix(".materials.json")
        raw = project.read_bytes()
        doc = json.loads(raw)
        data = json.loads(manifest.read_bytes())
        assert digest(raw) == data["studio_project_sha256"]
        assert data["model_sha256"] == MODEL and data["linked_config_sha256"] == CONFIG
        assert data["geometry_basis"]["study"] == "OutriggerBeamsB21"
        assert data["load_inputs"] == {"review_only": True}
        assert not data["fvd_override_problems"] and not data.get("fvd_replaced_braces")
        support, mesh = [set(map(str, data[k])) for k in ("physical_support_tags", "omitted_source_wall_mesh_restraint_tags")]
        assert len(support)==32 and len(mesh)==44 and not support&mesh and support|mesh==set(case.payload["supports"])
        key = "tag" if tcl else "id"
        sections = {s[key]:s for s in doc["sections"]}
        assignments = data["element_assignments"]
        assert len({el[key] for el in doc["elements"]}) == len(assignments) == 17862
        assert Counter(a["source_role"] for a in assignments) == Counter({
            "BEAM":3300,"COLUMN":450,"BRACE":112,"COUPLING BEAM":200,
            "SHEAR WALL":3400,"WALL STEEL PLATE":3400,"FLOOR":7000})
        signature, receivers, plates, walls = [], set(), {}, set()
        for el, a in zip(doc["elements"], assignments, strict=True):
            assert el[key] == a["studio_element"]
            role, source, group = a["source_role"], a["source_object"], a["selection_group"]
            signature.append((source,role,group))
            nodes = tuple(el["nodes"])
            if role == "BRACE":
                assert "406.4 × 21 mm" in group
                area = sections[el["sec"]]["A"]/1e6 if tcl else el["area"]
                assert math.isclose(area, math.pi*.021*(.4064-.021))
            elif role == "WALL STEEL PLATE":
                thickness = sections[el["sec"]]["t"] if tcl else sections[el["section_id"]]["h"]*1000
                plates[nodes] = thickness
            elif role == "SHEAR WALL":
                walls.add(nodes)
            elif role == "BEAM" and "950 × 1150 mm" in group:
                receivers.add(source)
        assert len(receivers)==56 and len(walls)==3400 and plates.keys()==walls and set(plates.values())=={36,55}
        signatures.append(sorted(signature))
        # The stock writer labels generic trials as having proposed devices, even on M5.
        if tcl:
            doc["settings"]["thesis_beam_review"] = note
        else:
            doc["meta"]["description"] = note
        data["linked_export"] = "OutriggerBeams/B21/Cases/M5"
        files[project.name] = encoded(doc)
        data["studio_project_sha256"] = digest(files[project.name])
        files[manifest.name] = encoded(data)
        assert all(b"Users" not in files[n] for n in (project.name, manifest.name))
        row[lang+"_file"] = project.name
        row[lang+"_sha256"] = data["studio_project_sha256"]
        row[lang+"_manifest_sha256"] = digest(files[manifest.name])
    assert signatures[0] == signatures[1]
    row.update(physical_supports=32, mesh_restraints=44, assignment_rows=len(signatures[0]),
               assignment_sha256=digest(json.dumps(signatures[0],separators=(",",":")).encode("ascii")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--attach", action="store_true")
    args = parser.parse_args()
    out = args.destination.resolve()
    assert not out.is_relative_to(B21)
    out.mkdir(parents=True, exist_ok=True)
    target = out / ZIP
    assert not target.exists()
    inventory = out / "Interfaces52.csv"
    if args.attach:
        original = inventory.read_bytes()
        assert digest(original) == INITIAL
    case = frozen_case()
    files, row = {}, {}
    with TemporaryDirectory(dir=out) as temporary:
        folder = Path(temporary)
        studios(case,folder,files,row)
        revit(case,folder,files,row)
    files["README.txt"] = (
        "M5 B21 | Gorkha XY | geometry and material review only.\n"
        "Open B21_M5.ifc as an IFC reference for Revit. Keep each Studio project beside its materials.json.\n"
        "56 receivers 950 x 1150 mm, 112 CHS 406.4 x 21 mm, no FVD. Gross 600 mm walls.\n"
        "55 mm embedded plate on storeys 1-5, 36 mm above. Coupling beams 600 x 1500 mm.\n"
        "These copies exclude detailed reinforcement, solver links, loads and analysis results.\n"
        "The 75 mm link spacing belongs to the native run. No application import or approval is implied.\n"
    ).encode("utf8")
    buffer = io.BytesIO()
    with ZipFile(buffer,"w") as archive:
        for filename, data in sorted(files.items()):
            archive.writestr(ZipInfo(filename, date_time=(2026,12,30,0,0,0)),data,compress_type=ZIP_DEFLATED)
    payload = buffer.getvalue()
    with target.open("xb") as stream:
        stream.write(payload)
    assert target.read_bytes()==payload
    with ZipFile(target) as archive:
        assert set(archive.namelist())==files.keys() and archive.testzip() is None
        assert all(archive.read(k)==data for k,data in files.items())
    row.update(sync="VERIFIED REFERENCE", ifc_archive_sha256=digest(payload),
               evidence="B21 Gorkha XY identity, native solids and both Studio schemas. "+ZIP,
               scope="Geometry only. No application import, solver or reinforcement sync. T1 M5 is separate.")
    if args.attach:
        assert inventory.read_bytes()==original
        entries=list(csv.DictReader(io.StringIO(original.decode("utf8"))))
        last=entries[-1]
        assert last["study"]=="OutriggerBeamsB21" and last["model_sha256"]==MODEL and last["config_sha256"]==CONFIG
        last.update(row)
        stream=io.StringIO(newline="")
        writer=csv.DictWriter(stream,list(entries[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(entries)
        result=stream.getvalue().encode("utf8")
        assert result.splitlines()[:-1]==original.splitlines()[:-1]
        inventory.write_bytes(result)
        assert inventory.read_bytes()==result
    print(len(payload),row)


if __name__=="__main__":
    main()
