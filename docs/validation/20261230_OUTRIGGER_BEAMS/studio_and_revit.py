"""Files of a trial for both OpenSees Studios and for Revit.

The Studio pair comes from the usual writer of line beams. The IFC file uses the exporter of the present building (review 40) with the beam sizes and the plate schedule
of the trial, and its checks count every member again. Both show geometry only.
[REF docs/source/components/ui/studio_line_beams.py.md; docs/validation/20261229_REVIEW40/ifc40.py]

    python studio_and_revit.py studio <trial folder> [M0]
    python studio_and_revit.py revit <trial folder> [M0]       both from the project folder, M5 without a layout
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


def same_members(folder, layout):
    """Member counts of one layout. The Python and the Tcl edition must agree."""
    counts = [json.loads(p.read_bytes())["member_group_counts"] for p in sorted(folder.glob(f"*_{layout}_*.materials.json"))]
    if len(counts) != 2 or counts[0] != counts[1]:
        raise ValueError(f"{layout}: the two editions hold other members.")
    return counts[0]


def studio(trial, layout="M5"):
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
    write_pair(load_case(trial / "Cases" / layout), target)
    return dict(layout=layout, files=len(list(target.glob(f"*_{layout}_*"))), members=same_members(target, layout))


def _check_legs(layout, drawing, devices, frames, nodes):
    """Check the host and the distinct work point of each damper against the prepared nonlinear input."""
    from components.ui.assignment_geometry import _xyz

    steel, count = {"M2": (0, 20), "M4": (36, 20), "M6": (72, 40)}[layout]
    remaining = {str(f["object"]): f for f in frames if f["category"] == "BRACE"}
    installed = {str(d["source_frame"]): d for d in devices}
    if (len(remaining) != steel + count or len(drawing) != steel + count
            or len(installed) != count or len(devices) != count or len({d["tag"] for d in devices}) != count):
        raise ValueError(f"{layout}: wrong or duplicate brace or device inventory.")
    for leg in drawing:
        key = leg["object_id"]
        frame = remaining.pop(key, None)
        if frame is None:
            raise ValueError(f"{layout}: missing or duplicated host {key}.")
        ends = sorted((_xyz(nodes[str(n)]) for n in frame["nodes"]), key=lambda v: v[2])
        d = installed.pop(key, None)
        if d is None:
            valid = (leg["kind"] == "CHS" and frame["properties"].get("round_m") == [.4064, .02]
                     and ends == [leg["a"], leg["b"]])
        else:
            axis = [_xyz(nodes[str(d[k])]) for k in ("node_i", "node_j")]
            valid = (leg["kind"] == d["kind"] == "FVD" and leg["host"] == ends
                     and ends[0] == axis[0] and axis == [leg["a"], leg["b"]]
                     and all(d[k] == leg[k] for k in ("tag", "storey", "bay"))
                     and d["parameters"] == {k: leg[k] for k in ("Cd", "K", "alpha")}
                     and d["cd_factor"] == 1 and leg["Cd"] == 5200 and leg["alpha"] == .4)
        if not valid:
            raise ValueError(f"{layout}: different brace or damper path at {key}.")
    if installed or remaining:
        raise ValueError(f"{layout}: unmatched leg.")
    return steel, count


def same_dampers(new, old):
    """Require two cases with the same nodes, braces and damper places. Only the beams of the new case may differ.

    A trial without a prepared nonlinear run takes its written dampers from Trial 1. This is allowed only when both have the same frame around them.
    """
    from components.model import damper_hosts

    payloads, reviews = [], []
    for case in (new, old):
        raw = (case / MODEL).read_bytes()
        payloads.append(json.loads(raw))
        reviews.append(json.loads(damper_hosts.review_path(case, hashlib.sha256(raw).hexdigest()).read_bytes())["proposed"])
    legs = [{str(f["object"]): (f["nodes"], f["properties"].get("round_m")) for f in p["frames"] if f["category"] == "BRACE"} for p in payloads]
    if payloads[0]["nodes"] != payloads[1]["nodes"] or not legs[0] or legs[0] != legs[1] or not reviews[0] or reviews[0] != reviews[1]:
        raise ValueError(f"{new.name}: the dampers or the braces differ from Trial 1.")


def _damped_geometry(case, sums, card, drawing):
    """Require the trial assembly, written devices and checked Gorkha XY assignment to agree."""
    from types import SimpleNamespace
    from components.model import damper_hosts
    from components.ui import assignment_geometry as geometry, r90_revit

    layout = case.name
    trial = case.parents[1]
    checked = sums
    if trial.name != "T1":                                  # no prepared run of its own: the dampers of Trial 1, after the comparison above
        trial = trial.with_name("T1")
        same_dampers(case, trial / "Cases" / layout)
        checked = {k: hashlib.sha256((trial / "Cases" / layout / f).read_bytes()).hexdigest() for k, f in (("model_sha256", MODEL), ("config_sha256", CONFIG))}
    root = trial / "Nonlinear_M0_M6" / "Prepared" / f"OutriggerBeamsT1_{layout}_Gorkha_XY_ULS_1"
    identity = json.loads((root / "Identity.json").read_bytes())
    built = json.loads((trial / f"Built_{layout}.json").read_bytes())
    raw = (root / f"{layout}_Gorkha_XY_ULS_1" / "Inputs.json").read_bytes()
    inputs = json.loads(raw)
    job, binding = identity["job"], identity["binding"]
    devices = inputs["devices"]
    stack = card["core_trial"]["plate_schedule_mm"]
    if (built["layout"] != inputs["layout"] or inputs["layout"] != layout
            or job["layout"] != layout or job["id"] != root.name or binding["job"] != root.name
            or card["outrigger_layout"]["variant"] != layout or not card["outrigger_layout"]["damped"]
            or any(src[k] != v for src in (built, job, binding, inputs) for k, v in checked.items())
            or binding["inputs_sha256"] != hashlib.sha256(raw).hexdigest()
            or identity["config"]["supplemental_fvd"] != dict(devices=devices, host_policy="REPLACE")
            or job["plate_schedule_mm"] != stack):
        raise ValueError(f"{layout}: inconsistent prepared trial identity.")
    payload = json.loads((case / MODEL).read_bytes())
    hosts = damper_hosts.trial_hosts(case, sums["model_sha256"], sums["config_sha256"], card)
    review = json.loads(damper_hosts.review_path(case, sums["model_sha256"]).read_bytes())
    if (payload["config_sha256"] != sums["config_sha256"] or set(hosts) != {d["source_frame"] for d in devices}
            or len(review["proposed"]) != len(devices)
            or any(any(device[k] != v for k, v in host.items()) for device, host in zip(devices, review["proposed"]))):
        raise ValueError(f"{layout}: damper review differs from the prepared devices.")
    own = json.loads((case.parents[1] / f"Built_{layout}.json").read_bytes())
    if any(own[k] != v for k, v in sums.items()) or own["dampers"] != built["dampers"]:
        raise ValueError(f"{layout}: the build receipt belongs to another model.")
    counts = _check_legs(layout, drawing["layouts"][layout]["legs"], devices, payload["frames"], payload["nodes"])
    if counts != (built["steel_legs"], built["dampers"]):
        raise ValueError(f"{layout}: build count mismatch.")
    # Derive the rectangular solids from this layout. The shared snapshot supplies only the checked legs.
    native = SimpleNamespace(root=case, payload=payload, model_sha256=sums["model_sha256"])
    frames, panels = [], []
    shells = collections.defaultdict(set)
    for shell in payload["shells"]:
        prop = shell["properties"]
        if shell["category"] == "SHEAR WALL":
            shells[str(shell["object"])].add((prop["thickness"], prop.get("steel_plate_m")))
    for part in r90_revit.members(native, layout={"legs": len(hosts)}, plate=.036, storey_height_m=geometry.LEVELS):
        if part.kind in ("WALL", "BRACE", "FVD"):
            continue
        row = geometry._panels(part)   # PLATE yields a gross pier. The writer splits its actual skins below.
        if part.kind == "PLATE":
            expected = {(.6, stack[part.level-1] / 1000)}
            if any(shells[oid] != expected for oid in part.source.split("/")):
                raise ValueError(f"{layout}: wall plate mismatch at {part.key}.")
        if part.kind == "BEAM":
            width, depth = (card[k][part.source] / 1000 for k in ("beam_widths_mm", "beam_depths_mm"))
            if min(row["size"][:2]) != width or row["size"][2] != depth:
                raise ValueError(f"{layout}: beam dimensions differ at {part.key}.")
        (frames if part.kind in ("BEAM", "COLUMN") else panels).append(row)
    return dict(drawing, frames=frames, panels=panels), counts


def revit(trial, layout="M5", *, destination=None):
    from tools.preview50_wall import trial_ifc as old

    case = trial / "Cases" / layout
    card = json.loads((case / CONFIG).read_bytes())
    stack = card["core_trial"]["plate_schedule_mm"]
    lib = runpy.run_path(str(old.EXPORTER))
    model = old._model(lib, f"OutriggerBeams{trial.name}_{layout}", 1798566600)
    beams, plates, braces = {}, [], 0
    sums = {k: hashlib.sha256((case / f).read_bytes()).hexdigest() for k, f in (("model_sha256", MODEL), ("config_sha256", CONFIG))}
    drawing = lib["read_snapshot"]()
    counts = None
    if layout in ("M2", "M4", "M6"):
        drawing, counts = _damped_geometry(case, sums, card, drawing)
    for part in lib["parts"](drawing, layout, stack, plates):
        if part.kind == "BEAM":
            width, depth = (card[k][part.key[5:]] for k in ("beam_widths_mm", "beam_depths_mm"))
            part = resized(part, width, depth, lib["r"].box)
            beams[part.key] = dict(storey=part.level, level_m=model.level_z[part.level], b_mm=width, h_mm=depth, global_id=model.add(part))
        else:
            braces += part.kind == "BRACE"
            model.add(part)
    expected = collections.Counter(lib["r"].FIXED_COUNTS)
    expected.update(BRACE=counts[0] if counts else braces, FVD=counts[1] if counts else 0)
    text = old._finish(model)
    products = old._verify(text, beams, model, expected)
    target = (destination or trial / "Revit") / f"{trial.name}_{layout}.ifc"
    target.parent.mkdir(exist_ok=True)
    receipt = target.with_name(f"{layout}.json")
    if receipt.exists() or target.exists():
        raise FileExistsError(f"Keep existing {layout} IFC and receipt. Use a fresh destination.")
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
    if target.read_bytes() != text.encode():
        raise ValueError("IFC readback failed.")
    with receipt.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(dict(sums, file=target.name, sha256=hashlib.sha256(text.encode()).hexdigest()), indent=1) + "\n")
    sizes = collections.Counter((r["storey"], f"{r['b_mm']:.0f} x {r['h_mm']:.0f}") for r in beams.values() if r["storey"] in (12, 13, 25))
    return dict(file=target.name, products=len(products), braces=braces, dampers=expected["FVD"], plates=len(plates), beams={f"storey {k[0]}, {k[1]}": n for k, n in sorted(sizes.items())})


if __name__ == "__main__":
    print(json.dumps(dict(studio=studio, revit=revit)[sys.argv[1]](Path(sys.argv[2]).resolve(), *sys.argv[3:]), ensure_ascii=False))
