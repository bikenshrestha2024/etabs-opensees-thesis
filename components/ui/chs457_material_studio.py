"""Make isolated M60 material views from matched CHS457 projects.
[REF docs/source/components/ui/chs457_material_studio.py.md]
"""

import json
from html import escape
from math import isclose, sqrt
from pathlib import Path

from components.nbc105.chs457_net import wall_card
from components.nbc105.p28_linear import require
from components.shared.file_hashing import sha256_file
from components.ui import chs457_export as export
from components.ui.opensees_studio_case import load_case

WALL = "Shear walls · 600 mm"
PLATE = "Steel plates in the walls · 28 mm"
BEAM = "Coupling beams · 600 × 1500 mm"
COMMENT = (
    "VIEW ONLY · CHS457_NET60. M60 concrete in a 600 mm wall envelope with a central 28 mm plate. "
    "M45 coupling beams. Use CHS457_NET60/Run for analysis. The shell shown here has physical "
    "dimensions and the M60 material modulus. The solver uses net concrete and state modifiers."
)
WALL_NAME = "M60 shear walls · 600 mm · P28"
BEAM_NAME = "M45 coupling beams · 600 × 1500 mm"


def _convert(data, py, title, count):
    key, section = ("id", "section_id") if py else ("tag", "sec")

    def find(label):
        matches = [s for s in data["sections"] if s["name"] == label]
        require(len(matches) == 1, "ambiguous or absent section " + label)
        return matches[0]

    wall, plate, beam = map(find, (WALL, PLATE, BEAM))
    require(
        isclose(wall["h"], 0.6 if py else 600)
        and isclose(plate["h"], 0.028 if py else 28),
        "wrong thickness",
    )

    def assigned(s):
        return [e for e in data["elements"] if e.get(section) == s[key]]

    panels = assigned(wall)
    plates = assigned(plate)
    nodes = {tuple(e["nodes"]) for e in panels}
    require(
        len(nodes) == len(panels) == len(plates) == count
        and nodes == {tuple(e["nodes"]) for e in plates},
        "unpaired P28",
    )
    wall["name"] = WALL_NAME
    beam["name"] = BEAM_NAME
    # M60 physical modulus is in kPa in the Python edition, kN/mm² in Tcl.
    modulus = 5000 * sqrt(60) * (1000 if py else 0.001)
    require(
        all(m[key] != 8 for m in data["materials"]), "wall material tag already in use"
    )
    material = {
        key: 8,
        "E": modulus,
        "name": "M60 · wall envelope only",
        "rho": 0,
        "nu": 0.2,
    }
    data["materials"].append(material)
    data["ground_motions"] = []

    def relabel(label):
        return label.replace(WALL, WALL_NAME).replace(BEAM, BEAM_NAME)

    if py:
        # ElasticMembranePlateSection stores the modulus directly.
        material.update(type="ElasticIsotropic")
        wall["E"] = modulus
        data["meta"] = {
            "name": title,
            "description": COMMENT,
            "units": data["meta"]["units"],
        }
        for g in data["groups"]:
            g["name"] = relabel(g["name"])
        for k in ("time_series", "load_patterns", "analyses"):
            data[k] = []
    else:
        material.update(kind="Elastic", category="Concrete")
        data["title"] = title + " · VIEW ONLY · M60 walls"
        cfg = data["settings"]
        for k in (
            "thesis_excitation_patterns",
            "thesis_load_inputs",
            "thesis_linked_analysis_results",
        ):
            cfg.pop(k, None)
        cfg["thesis_chs457"] = COMMENT
        for e in panels:
            require(e["mat"] == 2, "unexpected shell material")
            e["mat"] = 8
        for k in ("cases", "nodal_loads", "elem_loads", "combos"):
            data[k] = []
        data["structure_groups"] = {
            relabel(k): v for k, v in data["structure_groups"].items()
        }


def _write(folder, path, py, title, source_model):
    data = json.loads(path.read_bytes())
    require(source_model in str(data["meta" if py else "settings"]), "unbound project")
    _convert(data, py, title, 3400)
    target = folder / (title + path.suffix)
    tmp = target.with_suffix(target.suffix + ".tmp")
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False)
    require(
        source_model not in raw
        and "Linked_Analysis_Results" not in raw
        and "file:///" not in raw,
        "old model link",
    )
    tmp.write_text(raw, encoding="utf-8")
    check = json.loads(tmp.read_bytes())
    require(check == data, "serialization mismatch")
    before = json.loads(path.read_bytes())
    require(
        before["nodes"] == check["nodes"]
        and before["diaphragms" if py else "constraints"]
        == check["diaphragms" if py else "constraints"],
        "changed nodes or constraints",
    )
    for old, new in zip(before["elements"], check["elements"], strict=True):
        expected = old
        if not py and old["group"] == "SHEAR WALL":
            expected = old | {"mat": 8}
        require(expected == new, "changed element")
    tmp.replace(target)
    return {
        "name": target.name,
        "sha256": sha256_file(target),
        "source_sha256": sha256_file(path),
        "nodes": len(check["nodes"]),
        "elements": len(check["elements"]),
    }


def _page(records):
    content = []
    for name, projects in records.items():
        links = "".join(
            f'<td><a href="{escape(p["name"])}">{edition} · {Path(p["name"]).suffix}</a></td>'
            for edition, p in projects.items()
        )
        content.append(f'<tr><th scope="row">{name}</th>{links}</tr>')
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CHS457 · M60 wall views</title>
<style>body{max-width:760px;margin:auto;padding:1rem;font:16px/1.5 system-ui;color:#153450}
h1{font-size:1.6rem}table{width:100%;border-collapse:collapse;text-align:left}
td,th{padding:.65rem .35rem;border-bottom:1px solid #ccd9e6}thead{background:#edf4fc}
a{color:#075998}a:hover{color:#913a0a}aside{padding:.7rem;background:#fff4dd;border-left:4px solid #bd7c25}</style>
<main><h1>CHS457 · M60 wall views</h1><aside>"""
        + COMMENT
        + """</aside>
<p>Open a project with the indicated Studio edition. All seven share the same wall dimensions and steel plate. The 3,400 concrete panels and 3,400 plate panels share their nodes. Beam links, slab sections, supports and device locations retain the original geometry.</p>
<table><thead><tr><th>Layout</th><th>OpenSeesPy Studio</th><th>Tcl Studio</th></tr></thead><tbody>"""
        + "".join(content)
        + """</tbody></table>
<p>The physical M60 modulus is 38,729.83 MPa. The original review properties of the remaining materials are preserved. No analysis cases, loads, records or solved results are attached.</p>
<a href="../CHS457/index.html#wall-bars">Wall reinforcement and reactions</a> · <a href="Views.json">Project hashes and wall parameters</a></main></html>"""
    )


def build(study):
    """Create 14 separate view-only files, a manifest and an index.
    [REF docs/source/components/ui/chs457_material_studio.py.md]
    """
    study = Path(study).resolve()
    folder = study / "REPORTS/ALL_LAYOUTS/StudioNet60"
    folder.mkdir(parents=True, exist_ok=True)
    records = {}
    for name in export.COUNTS:
        case = load_case(study / name)
        row = json.loads((case.root / export.TRIAL).read_bytes())
        require(
            row["model"] == case.model_sha256
            and row["config"] == case.config_sha256
            and row["layout"] == name,
            "trial mismatch",
        )
        files = export._projects(case, row)
        records[name] = {}
        for edition, filename in files.items():
            source = case.root / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio" / filename
            title = f"CHS457_NET60_{name}_P28_View_{edition}"
            records[name][edition] = _write(
                folder, source, edition == "OpenSeesPy", title, row["model"]
            )
    index = folder / "index.html"
    index.write_text(_page(records), encoding="utf-8")
    receipt = {
        "scope": COMMENT,
        "analysis_folder": "CHS457_NET60/Run",
        "wall_E_MPa": 5000 * sqrt(60),
        "solver_wall_card": wall_card(),
        "layouts": records,
        "index_sha256": sha256_file(index),
    }
    (folder / "Views.json").write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return index
