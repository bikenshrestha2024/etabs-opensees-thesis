"""Revit files of the study with the common sizes: one complete IFC model for each layout M0 to M6.

[REF docs/source/components/ui/common_revit.py.md]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from components.model.common_sections import CURRENT_STUDY, FRAMES, LOWER_STOREYS, ROUND_MM, STOREY_MM, case_differences, plate_schedule
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.sections.retained_fvd import study_layout
from components.shared.file_hashing import sha256_file
from components.ui import r90_revit as rev

LAYOUTS = tuple(f"M{i}" for i in range(7))
MANIFEST = "Revit.json"
STOREY_HEIGHT_M = tuple(h / 1000 for h in STOREY_MM)


def folder(root):
    """Folder of the files inside the REPORTS folder of the study. [REF docs/source/components/ui/common_revit.py.md]"""
    return rev.reports_root(Path(root) / "M0") / rev.TOGETHER / "Revit"


def write_ifc(out, layout, parts):
    """Write one layout as an IFC2x3 file in metres. [REF docs/source/components/ui/common_revit.py.md]"""
    tag = "Common_" + layout
    model = rev.Ifc(tag, storey_height_m=STOREY_HEIGHT_M)
    for part in parts:
        model.add(part)
    text = model.finish()
    for old, new in ((f"R90_{tag}_P25.ifc", f"{tag}.ifc"), ("OpenSees R90 geometry", "OpenSees geometry"), ("'R90'", "'Common sizes'"), (f"'R90 {tag}'", f"'{layout}'")):
        text = text.replace(old, new)
    path = Path(out) / f"{tag}.ifc"
    path.write_text(text, encoding="ascii")
    return path


def export(case, out):
    """Write one saved layout and return its counts. Other sizes than the common ones stop the export.

    [REF docs/source/components/ui/common_revit.py.md]
    """
    name = Path(case.root).name
    other = case_differences(case.root)
    if other:
        raise ValueError(f"{name} does not have the common sizes. {'. '.join(other)}")
    layout = study_layout(case)
    if layout is None:
        raise ValueError(f"{name} needs its damper review and wall mesh plan before the export.")
    study = json.loads(case.config_path.read_bytes()).get("member_scope", {}).get("study", CURRENT_STUDY)
    parts = list(rev.members(case, layout=layout, plate=plate_schedule(study), storey_height_m=STOREY_HEIGHT_M))
    counts = Counter(p.kind for p in parts)
    if counts != Counter({**rev.FIXED_COUNTS, "BRACE": layout["braces"], "FVD": layout["legs"]}):
        raise ValueError(f"{name} has another number of members: {dict(counts)}")
    blocked = [x for x in rev.conflicts(parts, storey_height_m=STOREY_HEIGHT_M) if x["scope"] == "OPENING_ENVELOPE" and not x["second"].startswith("S")]
    write_ifc(out, name, parts)
    rev.table(Path(out) / f"Common_{name}_members.csv",
              [dict(member=p.key, family=p.kind, storey=p.level, section=p.section, model_objects=p.source) for p in parts])
    supports = []
    for tag in PROJECT_PRIMARY_32:
        x, y, z = case.payload["nodes"][str(tag)]
        supports.append(dict(support=tag, x_m=x, y_m=y, z_m=z))
    rev.table(Path(out) / f"Common_{name}_supports.csv", supports)
    beam_sizes = sorted({p.section for p in parts if p.kind == "BEAM"})
    plates = sorted({p.section for p in parts if p.kind == "PLATE"}, reverse=True)
    return dict(layout=name, model=case.model_sha256, config=case.config_sha256, beams=beam_sizes, plates=plates, braces=layout["braces"], dampers=layout["legs"], objects=len(parts), openings_to_review=len(blocked))


def write_index(out, rows):
    """Write the page behind the Revit button and the fingerprints of the files. [REF docs/source/components/ui/common_revit.py.md]"""
    out = Path(out)
    lines = "".join(f'<tr><td><a href="Common_{r["layout"]}.ifc">Common_{r["layout"]}.ifc</a></td><td>{r["objects"]:,}</td><td>{r["braces"]}</td><td>{r["dampers"]}</td></tr>' for r in rows)
    # Read the exported geometry. A nominal base size can conceal transfer beams.
    sets = {tuple(sorted(r["beams"])) for r in rows}
    if len(sets) != 1 or not all(sets) or not set(next(iter(sets))) <= FRAMES["BEAM"].keys():
        raise ValueError("Missing, mixed or unrecognised beam sizes in IFC exports")
    beams = sorted(next(iter(sets)), key=lambda s: int(s.split()[1].split("*")[0]))
    plates = " and ".join(sorted({s.removeprefix("Steel ") for r in rows for s in r["plates"]}, reverse=True))
    plates += f", the thicker one in storeys 1 to {LOWER_STOREYS}" if " and " in plates else ""
    column = next(iter(FRAMES["COLUMN"])).split()[1].split("*")
    if len(column) != 2 or column[0] != column[1]:
        raise ValueError("Review requires square columns")
    beam = ", ".join(s.removeprefix("Beam ").replace("*", " × ") for s in beams)
    page = f"""<!doctype html><meta charset="utf-8"><title>Common sizes · Revit</title>
<style>body{{font:17px/1.55 Segoe UI,sans-serif;color:#15324b;max-width:900px;margin:4% auto;padding:18px}}table{{width:100%;text-align:left;border-collapse:collapse}}td,th{{padding:9px;border-bottom:1px solid #cbd7df}}</style>
<h1>Common sizes · Revit</h1>
<p>In Revit choose <b>Insert → Link IFC</b> and one layout below. All files share the same origin and storeys.</p>
<table><tr><th>File</th><th>Members</th><th>Steel braces</th><th>Dampers</th></tr>{lines}</table>
<p>Beams {beam} mm, columns {int(column[0]):,} mm square, storeys 4.00 m except 3.80 m between L12–13 and L24–25, walls 600 mm with a steel plate of {plates}, coupling beams 600 × 1,500 mm, slabs 140 mm, braces round tube {ROUND_MM[0]} × {ROUND_MM[1]} mm without ribs.</p>
<p>The members follow the axes of the analysis model, so solids overlap at joints. A damper is shown only as its axis. Bars, studs, welds and gusset plates are not included. Research geometry, not for fabrication.</p>"""
    index = out / "index.html"
    index.write_text(page, encoding="utf-8", newline="\n")
    files = {p.name: sha256_file(p) for p in [index, *(out / f"Common_{r['layout']}.ifc" for r in rows)]}
    (out / MANIFEST).write_text(json.dumps(dict(layouts={r["layout"]: r for r in rows}, files=files), indent=2) + "\n", encoding="utf-8", newline="\n")
    return index


def page(case):
    """The page for this exact saved model, or None when the files are missing, changed or made from another model.

    [REF docs/source/components/ui/common_revit.py.md]
    """
    try:
        name = Path(case.root).name
        out = folder(Path(case.root).parent)
        saved = json.loads((out / MANIFEST).read_text(encoding="utf-8"))
        row = saved["layouts"][name]
        if (row["model"], row["config"]) != (case.model_sha256, case.config_sha256):
            return None
        if any(sha256_file(out / f) != saved["files"][f] for f in ("index.html", f"Common_{name}.ifc")):
            return None
        return out / "index.html"
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return None


def generate(root):
    """Write all seven layouts of a study. It only reads the saved models. [REF docs/source/components/ui/common_revit.py.md]"""
    root = Path(root).resolve()
    out = folder(root)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in LAYOUTS:
        rows.append(export(rev.load_case(root / name), out))
        print("[REVIT] {layout} {objects:,} members · {braces} braces · {dampers} dampers · {openings_to_review} openings to review".format(**rows[-1]), flush=True)
    return write_index(out, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Study folder with M0 to M6")
    print("[OUTPUT]", generate(parser.parse_args().root))
