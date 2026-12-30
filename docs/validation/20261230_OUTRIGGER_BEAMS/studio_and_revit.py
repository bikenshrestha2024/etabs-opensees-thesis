"""Files of a trial for both OpenSees Studios and for Revit.

The Studio pair comes from the usual writer of line beams. The IFC file uses the exporter of the present building (review 40) with the beam sizes and the plate schedule
of the trial, and its checks count every member again. Both show geometry only.
[REF docs/source/components/ui/studio_line_beams.py.md; docs/validation/20261229_REVIEW40/ifc40.py]

    python studio_and_revit.py studio <trial folder>
    python studio_and_revit.py revit <trial folder>       both from the project folder
"""
from __future__ import annotations

import collections
from dataclasses import replace
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import runpy
import sys

sys.path.insert(0, str(Path.cwd()))
CONFIG, MODEL = "OpenSees_Complete_Model_Config_V118.json", "OpenSees_Complete_Model_Data_V118.json"


def resized(part, width_mm, depth_mm, box):
    """A 6 m beam part with another size. Its top stays at the floor level."""
    body, = part.bodies
    x, y, z = body.centre
    dx, dy, dz = body.size
    if not math.isclose(max(dx, dy), 6.):
        raise ValueError(f"{part.key} is not a beam of 6 m.")
    size = (6., width_mm / 1e3, depth_mm / 1e3) if dx > dy else (width_mm / 1e3, 6., depth_mm / 1e3)
    return replace(part, section=" x ".join(f"{1e3 * v:.0f}" for v in size) + " mm", bodies=(box((x, y, z + dz / 2 - depth_mm / 2e3), size),))


def studio(trial):
    """The writer checks a model against the common sizes. A trial has its own table of them, in its engine, which is only read here."""
    os.environ.setdefault("OPENSEES_LINTEL_FY_MPA", "550")
    import components.model as package

    name = "components.model.common_sections"
    spec = importlib.util.spec_from_file_location(name, trial / "Engine/components/model/common_sections.py")
    package.common_sections = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package.common_sections)
    from components.ui.opensees_studio_case import load_case
    from components.ui.studio_line_beams import write_pair

    target = trial / "Studios"
    target.mkdir(exist_ok=True)
    write_pair(load_case(next((trial / "Cases").glob("M?"))), target)
    counts = {p.name: json.loads(p.read_bytes())["member_group_counts"] for p in target.glob("*.materials.json")}
    first, second = counts.values()
    if first != second:
        raise ValueError("The two editions hold other members.")
    return dict(files=sorted(p.name for p in target.iterdir()), members=first)


def revit(trial):
    from tools.preview50_wall import trial_ifc as old

    case = next((trial / "Cases").glob("M?"))
    layout, card = case.name, json.loads((case / CONFIG).read_bytes())
    stack = card["core_trial"]["plate_schedule_mm"]
    lib = runpy.run_path(str(old.EXPORTER))
    model = old._model(lib, f"OutriggerBeams{trial.name}_{layout}", 1798566600)
    beams, plates, braces = {}, [], 0
    for part in lib["parts"](lib["read_snapshot"](), layout, stack, plates):
        if part.kind == "BEAM":
            width, depth = (card[k][part.key[5:]] for k in ("beam_widths_mm", "beam_depths_mm"))
            part = resized(part, width, depth, lib["r"].box)
            beams[part.key] = dict(storey=part.level, level_m=model.level_z[part.level], b_mm=width, h_mm=depth, global_id=model.add(part))
        else:
            braces += part.kind == "BRACE"
            model.add(part)
    expected = collections.Counter(lib["r"].FIXED_COUNTS)
    expected.update(BRACE=braces, FVD=0)
    text = old._finish(model)
    products = old._verify(text, beams, model, expected)
    target = trial / "Revit" / f"{trial.name}_{layout}.ifc"
    target.parent.mkdir(exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    sums = {k: hashlib.sha256((case / f).read_bytes()).hexdigest() for k, f in (("model_sha256", MODEL), ("config_sha256", CONFIG))}
    (target.parent / f"{layout}.json").write_text(json.dumps(dict(sums, file=target.name, sha256=hashlib.sha256(target.read_bytes()).hexdigest()), indent=1) + "\n", encoding="utf-8")
    sizes = collections.Counter((r["storey"], f"{r['b_mm']:.0f} x {r['h_mm']:.0f}") for r in beams.values() if r["storey"] in (12, 13, 25))
    return dict(file=target.name, products=len(products), braces=braces, plates=len(plates), beams={f"storey {k[0]}, {k[1]}": n for k, n in sorted(sizes.items())})


if __name__ == "__main__":
    print(json.dumps(dict(studio=studio, revit=revit)[sys.argv[1]](Path(sys.argv[2]).resolve()), ensure_ascii=False))
