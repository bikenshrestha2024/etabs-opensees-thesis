"""Assemble a separate CHS 457.2 × 19.05 mm sensitivity and linked review files.

[REF docs/source/components/ui/chs457_export.py.md]
"""

from __future__ import annotations

import json
import math
import os
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from components.inputs.output_contract import atomic_json
from components.model import damper_hosts
from components.model import outrigger_layout as layouts
from components.model.common_sections import DAMPER, case_differences
from components.shared.disk_space import compress
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case

ROUND_MM = [457.2, 19.05]
SECTION = "457.2*19.05 CHS"
ROOT = "Common480_SHS350x16_R84x15_P28"
COUNTS = {
    "M0": (0, 0),
    "M1": (20, 0),
    "M2": (0, 20),
    "M3": (56, 0),
    "M4": (36, 20),
    "M5": (112, 0),
    "M6": (72, 40),
}
TRIAL = "CHS457_Trial.json"
SCOPE = (
    "CHS457 sensitivity with fixed P28, 480 x 1000 beams and R84 device work points. "
    "Historical reduced sizing only. CHS457 FVD demand and capacity remain unverified."
)


def _configure(cfg, name):
    trial = cfg["core_trial"]
    if (
        cfg["outrigger_layout"]["variant"] != name
        or trial.get("steel_rib_mm") != [84, 15]
        or not trial.get("inverted_v_steel")
        or trial.get("wall_plate_mm") != 28
    ):
        raise ValueError("Expected the inverted-V R84 study with P28 plates")
    for key in ("steel_rib_mm", "steel_width_mm", "steel_wall_mm", "brace_assumption"):
        trial.pop(key, None)
    trial.update(
        steel_round_mm=ROUND_MM,
        brace_assumption="457.2*19.05 CHS active steel only. Retain 400*400*20 host mass. Verify both.",
    )


def assemble(root, out, name):
    """Rebuild one trial from the R84 input audits, without solving or importing results.

    [REF docs/source/components/ui/chs457_export.py.md]
    """
    from components.model.assembly import prepare_complete_export

    root, out = Path(root).resolve(), Path(out).resolve()
    if (
        root.name != ROOT
        or name not in layouts.PRESETS
        or out.is_relative_to(root)
        or root.is_relative_to(out)
    ):
        raise ValueError("Use a new sibling of the R84 study")
    source, dest = root / name, out / name
    original = load_case(source)
    if case_differences(source, former=True):
        raise ValueError("Unexpected source sections")
    cfg = json.loads(original.config_path.read_bytes())
    _configure(cfg, name)
    receipt = json.loads((source / layouts.RECEIPT).read_bytes())
    dest.mkdir(parents=True)
    for key in (
        layouts.TOPOLOGY,
        layouts.ASSIGNMENTS,
        layouts.METADATA,
        layouts.LOADS,
        layouts.MATERIALS,
    ):
        if key != layouts.MATERIALS or (source / key).is_file():
            shutil.copyfile(source / key, dest / key)
    atomic_json(dest / layouts.CONFIG, cfg)
    _, report = prepare_complete_export(dest)
    if not report.get("elastic_assembled"):
        raise ValueError(report["assembly_errors"])
    receipt.update(
        model_sha256=sha256_file(dest / layouts.MODEL),
        reference_model_sha256=original.model_sha256,
        reference_config_sha256=original.config_sha256,
    )
    atomic_json(dest / layouts.RECEIPT, receipt)
    return load_case(dest)


def _devices(source, case):
    """Recompute the historical grid using its original records, with the new model pins."""
    from components.ui.opensees_studio_inputs import link_registered_motions
    from components.ui.studio_device_workflow import save_review, sizing

    name = case.root.name
    if not COUNTS[name][1]:
        return set()
    saved = damper_hosts.review_path(source.root, source.model_sha256)
    before = json.loads(saved.read_bytes())
    records = json.loads((saved.parent / "Motions/Linked_Motions.json").read_bytes())
    if (
        before["identity"]["model_sha256"] != source.model_sha256
        or before["identity"]["config_sha256"] != source.config_sha256
        or records["identity"] != before["identity"]
        or before["selected"] != DAMPER
    ):
        raise ValueError("Wrong historical damper assignment")
    link_registered_motions(case, Path(records["records"][0]["source"]).parent)
    fresh = sizing(case, before["archive"])
    if fresh["selected"] != DAMPER or fresh["proposed"] != before["proposed"]:
        raise ValueError(
            "Inverted-V pin locations or inherited device parameters changed"
        )
    fresh["scope"] = SCOPE
    save_review(case, fresh)
    return set(damper_hosts.hosts_for_case(case))


def _weight_delta(original, trial, hosts, counts):
    """Check the changed subset and recalculate each brace's two end loads and masses."""
    d, t = (v / 1000 for v in ROUND_MM)
    area = math.pi * t * (d - t)
    inertia = math.pi * (d**4 - (d - 2 * t) ** 4) / 64
    delta, active, kept = defaultdict(float), set(), set()
    for a, b in zip(original["frames"], trial["frames"], strict=True):
        key = str(a["object"])
        if a["category"] != "BRACE" or key in hosts:
            if a != b:
                raise ValueError(f"Changed frame or FVD host {key}")
            if a["category"] == "BRACE":
                kept.add(key)
            continue
        if key in active or not (
            a["release_i"] and a["release_j"] and a["brace_layout"] == "Inverted V"
        ):
            raise ValueError(f"Expected one pin-to-pin leg per brace {key}")
        active.add(key)
        p, q = a["properties"], b["properties"]
        expected = dict(
            p,
            section=SECTION,
            round_m=[d, t],
            A=area,
            Iy=inertia,
            Iz=inertia,
            J=2 * inertia,
        )
        if (
            expected.pop("ribs_m", None) != [0.084, 0.015]
            or q.keys() != expected.keys()
            or not all(
                math.isclose(q[k], v, rel_tol=1e-12)
                if isinstance(v, float)
                else q[k] == v
                for k, v in expected.items()
            )
            or dict(a, properties=q, physical_width_m=d, physical_depth_m=d) != b
        ):
            raise ValueError(f"Incorrect CHS section or changed axis {key}")
        for node in a["nodes"]:
            delta[str(node)] += (area - p["A"]) * p["weight"] * a["length"] / 2
    if kept != hosts or (len(active), len(kept)) != counts:
        raise ValueError("Unaccounted steel or FVD")
    for family in ("gravity", "unfactored_patterns"):
        old, new = original[family], trial[family]
        key = "Self Weight"
        if (
            {**old, key: new[key]} != new
            or old[key].keys() != new[key].keys()
            or not delta.keys() <= old[key].keys()
        ):
            raise ValueError("Unexpected change to applied loads")
        for n, vector in old[key].items():
            for i, (x, y) in enumerate(zip(vector, new[key][n], strict=True)):
                if not math.isclose(
                    x - y, delta.get(n, 0) if i == 2 else 0, abs_tol=1e-8
                ):
                    raise ValueError(f"Changed load at {n}, component {i}")
    old, new = original["nodal_mass"], trial["nodal_mass"]
    if (
        old.keys() != new.keys()
        or not delta.keys() <= old.keys()
        or any(
            not math.isclose((new[n] - old[n]) * 9.81, delta.get(n, 0), abs_tol=1e-8)
            for n in old
        )
    ):
        raise ValueError("Changed node mass distribution")
    change = sum(delta.values())
    if not math.isclose(
        trial["total_downward_load_kN"] - original["total_downward_load_kN"],
        change,
        abs_tol=1e-7,
    ):
        raise ValueError("Gravity ledger mismatch")
    return change


def verify(root, case):
    """Bind the sensitivity to its R84 reference after checking assignments, geometry and mass.

    [REF docs/source/components/ui/chs457_export.py.md]
    """
    name = case.root.name
    source = load_case(Path(root) / name)
    if case.root.is_relative_to(Path(root).resolve()) or case_differences(source.root, former=True):
        raise ValueError("An independent trial and intact R84 reference are required")
    lineage = json.loads((case.root / layouts.RECEIPT).read_bytes())
    if (lineage["reference_model_sha256"], lineage["reference_config_sha256"]) != (
        source.model_sha256,
        source.config_sha256,
    ):
        raise ValueError("R84 input was replaced after assembly")
    cfg = json.loads(source.config_path.read_bytes())
    _configure(cfg, name)
    if cfg != json.loads(case.config_path.read_bytes()):
        raise ValueError("Changed configuration outside CHS substitution")
    allowed = {
        "frames",
        "config_sha256",
        "gravity",
        "unfactored_patterns",
        "nodal_mass",
        "total_downward_load_kN",
        "gravity_by_pattern_kN",
        "load_provenance",
    }
    a, b = source.payload, case.payload
    if a.keys() != b.keys() or any(a[k] != b[k] for k in a.keys() - allowed):
        raise ValueError("Changed model outside the steel frames and weight ledger")
    hosts = _devices(source, case)
    change = _weight_delta(a, b, hosts, COUNTS[name])
    n, legs = COUNTS[name]
    data = {
        "layout": name,
        "model": case.model_sha256,
        "config": case.config_sha256,
        "reference_model": source.model_sha256,
        "reference_config": source.config_sha256,
        "braces": n,
        "legs": legs,
        "section": SECTION,
        "weight_change_kN": change,
        "preload_kN": b["total_downward_load_kN"],
        "scope": SCOPE,
    }
    if legs:
        data["damper_review"] = sha256_file(
            damper_hosts.review_path(case.root, case.model_sha256)
        )
    atomic_json(case.root / TRIAL, data)
    return data


def studio_trial(case):
    """Accept only an explicitly verified trial for Studio grouping, never a generic replacement.

    [REF docs/source/components/ui/chs457_export.py.md]
    """
    path = Path(case.root) / TRIAL
    if not path.is_file():
        return None
    row = json.loads(path.read_bytes())
    name = Path(case.root).name
    if (
        (name, case.model_sha256, case.config_sha256, SECTION)
        != (row["layout"], row["model"], row["config"], row["section"])
        or COUNTS[name] != (row["braces"], row["legs"])
        or row["legs"]
        and row["damper_review"]
        != sha256_file(damper_hosts.review_path(case.root, case.model_sha256))
    ):
        raise ValueError("Stale CHS457 trial receipt or changed damper review")
    return row


def _projects(case, row):
    """Read back both native formats and check the partition and pin coordinates."""
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.ui import studio_member_groups as groups

    name = row["layout"]
    directory = case.root / "09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio"
    seen, files = None, {}
    for edition, extension in (("OpenSeesPy", ".osmodel"), ("Tcl", ".ospj")):
        project = directory / f"CHS457_{name}_P28_{edition}{extension}"
        evidence = json.loads(project.with_suffix(".materials.json").read_bytes())
        if (
            evidence["studio_project_sha256"] != sha256_file(project)
            or evidence["chs457_trial"] != row
            or evidence["fvd_override_problems"]
            or set(evidence["physical_support_tags"]) != set(PROJECT_PRIMARY_32)
        ):
            raise ValueError(
                f"Stale Studio trial, damper problem or support change in {project.name}"
            )
        data = json.loads(project.read_bytes())
        py = extension == ".osmodel"
        parts = (
            {g["name"]: g["element_ids"] for g in data["groups"]}
            if py
            else data["structure_groups"]
        )
        elements = {e["id" if py else "tag"]: e for e in data["elements"]}
        expected = {
            "BEAM": 3300,
            "COLUMN": 300,
            "LARGE_COLUMN": 150,
            "FVD": row["legs"],
            "SHEAR WALL": 3400,
            "COUPLING BEAM": 200,
            "FLOOR": 7000,
        }
        wanted = {groups.SIZED[k]: n for k, n in expected.items()}
        brace = groups.brace_group(SECTION)
        wanted[brace] = row["braces"]
        wanted[groups.PLATES] = 3400
        if evidence["member_group_counts"] != wanted:
            raise ValueError(f"Unexpected group counts for {name}")
        wanted[groups.LINKS] = 600
        tags = [tag for label in wanted for tag in parts.get(label, [])]
        if (
            len(tags) != len(set(tags))
            or set(tags) != elements.keys()
            or len(tags) != len(data["elements"])
            or any(len(parts.get(k, [])) != v for k, v in wanted.items())
        ):
            raise ValueError(f"Incomplete or overlapping Studio groups for {name}")
        pin_map = {
            tag: (label, tuple(elements[tag]["nodes"]))
            for label in wanted
            for tag in parts.get(label, [])
        }
        if seen is not None and pin_map != seen:
            raise ValueError("Studio connectivity mismatch")
        seen = pin_map
        sections = {s["tag"]: s for s in data["sections"]} if not py else {}
        active = {
            f["object"]: f
            for f in case.payload["frames"]
            if f["properties"].get("round_m")
        }
        for item in evidence["element_assignments"]:
            if item["selection_group"] == brace:
                element = elements[item["studio_element"]]
                frame = active.pop(item["source_object"])
                area = element["area"] if py else sections[element["sec"]]["A"] / 1e6
                if frame["nodes"] != element["nodes"] or not math.isclose(
                    area, frame["properties"]["A"]
                ):
                    raise ValueError("Wrong brace area or pins")
        if active:
            raise ValueError("Missing Studio brace")
        files[edition] = project.name
        if os.name == "nt" and not project.with_suffix(".cmd").is_file():
            raise FileNotFoundError(project.with_suffix(".cmd"))
    return files


def _revit(case, row, directory):
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.ui import r90_revit as rev

    name = row["layout"]
    parts = list(rev.members(case, layout=row, plate=0.028))
    if Counter(p.kind for p in parts) != Counter(
        **rev.FIXED_COUNTS, BRACE=row["braces"], FVD=row["legs"]
    ):
        raise ValueError(f"Incomplete IFC model {name}")
    model = rev.Ifc(f"CHS457_{name}_P28")
    for part in parts:
        model.add(part)
    path = directory / f"Common_{name}.ifc"
    text = model.finish().replace(f"R90_{model.layout}_P25.ifc", path.name)
    text = text.replace("'R90'", "'CHS457'").replace(
        "'OpenSees R90 geometry'", "'OpenSees CHS457 geometry'"
    )
    text = text.replace(f"'R90 {model.layout}'", f"'{model.layout}'")
    if (
        text.count("IFCCIRCLEHOLLOWPROFILEDEF(") != row["braces"]
        or text.count(",0.2286,0.01905);") != row["braces"]
        or "SHS350" in text
    ):
        raise ValueError("Unexpected tube geometry")
    path.write_text(text, encoding="ascii")
    rev.table(
        directory / f"Common_{name}_members.csv",
        [
            {
                "member": p.key,
                "family": p.kind,
                "storey": p.level,
                "section": p.section,
                "model_objects": p.source,
                "global_id": rev.guid(model.layout + "/" + p.key),
            }
            for p in parts
        ],
    )
    rev.table(
        directory / f"Common_{name}_supports.csv",
        [
            dict(
                zip(
                    ("support", "x_m", "y_m", "z_m"),
                    (n, *case.payload["nodes"][str(n)]),
                    strict=True,
                )
            )
            for n in PROJECT_PRIMARY_32
        ],
    )
    clashes = list(rev.conflicts(parts))
    if clashes:
        rev.table(directory / f"Common_{name}_contacts.csv", clashes)
    return {
        "objects": len(parts),
        "plate_junctions": sum(r["scope"] == "PLATE_JUNCTION" for r in clashes),
        "opening_envelopes": sum(r["scope"] == "OPENING_ENVELOPE" for r in clashes),
    }


def _index(folder, rows):
    from components.ui.common_revit import MANIFEST

    lines = []
    for name, row in rows.items():
        base = f"../../../{name}/09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio/"
        projects = "".join(
            f'<td><a href="{base}{file}">{key}</a></td>'
            for key, file in row["studios"].items()
        )
        lines.append(
            f"<tr><th>{name}</th><td>{row['braces']}</td><td>{row['legs']}</td>"
            f"<td>{row['weight_change_kN']:+.4f}</td>{projects}"
            f'<td><a href="Common_{name}.ifc">IFC</a></td>'
            f'<td><a href="Common_{name}_members.csv">Members</a> · <a href="Common_{name}_supports.csv">Supports</a></td>'
            f'<td><a href="Common_{name}_contacts.csv">{row["plate_junctions"]} / {row["opening_envelopes"]}</a></td></tr>'
        )
    details = ""
    if (folder / "Trial_ends_and_base.ifc").is_file():
        details = ('<p><a href="Trial_ends_and_base.ifc">Link trial foundation and stub overlay</a> · '
                   '<a href="../CHS457/index.html#details">Check assumptions and results</a></p>'
                   '<p>Common to M0–M6. Link once at the same origin. Nine extension plates, 7,776 foundation studs '
                   'and 550 beam-end envelopes are proposals. Excludes anchor reinforcement, bar bends, '
                   'welds, raft and above-ground studs. Mass and stiffness of these additions are excluded.</p>')
    index = folder / "index.html"
    index.write_text(
        f"""<!doctype html><meta charset="utf-8"><title>P28 · CHS457 comparison</title>
<style>body{{font:16px/1.5 Segoe UI,sans-serif;color:#143144;max-width:1060px;margin:4% auto;padding:18px}}
table{{width:100%;text-align:left;border-collapse:collapse}}td,th{{padding:9px;border-bottom:1px solid #cbd7df}}
a{{color:#06558b}} thead{{background:#e9f3f7}}</style>
<h1>CHS 457.2 × 19.05 mm · M0–M6</h1>
<p>Trial steel legs have no ribs. Each 600 mm wall includes a centred 28 mm plate. Beam sections remain 480 × 1000 mm,
columns 1100 or 1250 mm square, coupling beams 600 × 1500 mm and slabs 140 mm.
ΔW is the modelled weight change from R84 in kN. Damper hosts contribute weight once.</p>
<table><thead><tr><th>Layout</th><th>CHS</th><th>FVD</th><th>ΔW</th><th colspan="2">Studio projects</th>
<th>Revit</th><th>Registers</th><th>Contacts</th></tr></thead><tbody>{"".join(lines)}</tbody></table>
{details}<p>Use Revit → Insert → Link IFC for one layout. The contact tables count plate intersections and opening envelope
overlaps, including floor slabs. These geometric checks need review. No connection hardware or reinforcement is shown.</p>
<p>For the linked Studio controls, open the matching .cmd beside the project. Both project files are review copies.
Analysis uses the saved case. FVDs are schematic axes with Cd 5200 and α 0.4 from the historical reduced study.
This comparison gives no CHS457 design approval, FVD qualification or nonlinear result.</p>""",
        encoding="utf-8",
    )
    files = {
        p.name: sha256_file(p)
        for p in folder.iterdir()
        if p.name != MANIFEST and p.is_file()
    }
    atomic_json(folder / MANIFEST, {"layouts": rows, "files": files})
    return index


def publish(out):
    """Publish and hash all seven IFC models after reading back both Studio projects.

    [REF docs/source/components/ui/chs457_export.py.md]
    """
    from components.ui import common_revit

    out = Path(out).resolve()
    if not all((out / name / TRIAL).is_file() for name in COUNTS):
        raise ValueError("All seven CHS457 trial receipts are required")
    folder = common_revit.folder(out)
    folder.mkdir(parents=True)
    rows = {}
    for name in COUNTS:
        case = load_case(out / name)
        row = studio_trial(case)
        if row is None:
            raise ValueError(f"Missing CHS verification receipt for {name}")
        projects = _projects(case, row)
        rows[name] = dict(row, studios=projects, **_revit(case, row, folder))
        print("[IFC]", name, rows[name]["objects"], flush=True)
    index = _index(folder, rows)
    print("[COMPRESSION]", compress(folder), flush=True)
    return index


def build(root, out):
    """Create all cases, projects, launchers, Revit links and checks in a fresh study.

    [REF docs/source/components/ui/chs457_export.py.md]
    """
    from components.ui.opensees_studio import main

    if any((Path(out) / name).exists() for name in COUNTS):
        raise FileExistsError("Select an unused study folder for the CHS trial")

    for name in COUNTS:
        case = assemble(root, out, name)
        verify(root, case)
        if main(
            [
                "--save-case-projects",
                str(case.root),
                "--project-name",
                f"CHS457_{name}_P28",
            ]
        ):
            raise ValueError(f"Studio export failed for {name}")
        print("[COMPRESSION]", compress(case.root), flush=True)
    return publish(out)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    print(build(args.root, args.out))
