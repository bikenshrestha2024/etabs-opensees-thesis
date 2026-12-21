"""Bind both M6 Studio review formats to the current native inverted V legs."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from math import dist, isclose, isfinite
from pathlib import Path

from components.inputs.output_contract import atomic_json, stage_new_report_bundle
from components.sections.verified_source_values import damping_coefficient

from . import m6_direct_view as view


def device_assignment(folder, model):
    """Read the exact assignment named by the run's assembly and trial."""
    raw = (folder / "Native_Device_Assignment.json").read_bytes()
    digest = sha256(raw).hexdigest()
    plan = json.loads(raw)
    scope = view.read(folder / "Native_Assembly_And_Gravity.json")["scope"]
    trial = view.read(folder / "Trial.json")
    rows = {item["solver_tag"]: item for item in plan["links"]}
    apex = Counter(r["node_j"] for r in rows.values())
    if not (
        scope["layout"] == plan["layout"] == "M6"
        and scope["device_layout"] == plan["configuration"] == "Inverted"
        and scope["model_sha256"]
        == plan["model_sha256"]
        == trial["model_sha256"]
        == model
        and scope["device_assignment_sha256"] == digest
        and scope["selection_sha256"]
        == plan["selection_sha256"]
        == trial["selection_sha256"]
        and set(scope["active_fvd_tags"]) == rows.keys()
        and plan["active"] == len(plan["links"]) == len(rows) == 40
        and set(apex.values()) == {2}
    ):
        raise ValueError(
            "The native M6 inverted V assignment does not match the Studio base"
        )
    return plan, rows, digest


def adapt(project, evidence, legs, digest, *, portable):
    """Map the checked native device endpoints and cards into one review schema."""
    name = "M6 inverted V · device geometry review"
    key, length = ("id", 1.0) if portable else ("tag", 1000.0)
    positions = {
        item[key]: item["coords"] if portable else [item[k] / length for k in "xyz"]
        for item in project["nodes"]
    }
    active = {
        item[key]: item
        for item in project["elements"]
        if item.get("type") == "TwoNodeLink" or item.get("kind") == "damper"
    }
    references = {r["studio_element"]: r for r in evidence["fvd_reference_materials"]}
    locations = {r["solver_tag"]: r for r in evidence["fvd_placement_locations"]}
    material = {item[key]: item for item in project["materials"]} if portable else {}
    if (
        active.keys() != legs.keys()
        or active.keys() != references.keys()
        or active.keys() != locations.keys()
    ):
        raise ValueError("Studio device tags do not match the native assignment")
    for tag, leg in legs.items():
        element, reference = active[tag], references[tag]
        nodes, parent, values = leg["nodes"], leg["parent_nodes"], leg["parameters"]
        k, c, a = (values[x] for x in ("K", "Cd", "alpha"))
        if not (
            element["nodes"] == reference["nodes"] == locations[tag]["nodes"] == parent
            and reference["source_frame"] == leg["source_frame"]
            and nodes == [leg["node_i"], leg["node_j"]]
            and all(n in positions for n in nodes)
            and isclose(
                dist(*(positions[n] for n in nodes)), leg["length_m"], abs_tol=1e-8
            )
            and all(isfinite(v) and v > 0 for v in (k, c, a))
            and a <= 1
        ):
            raise ValueError(
                f"Studio device {tag} has a different parent chord or invalid card"
            )
        card = dict(
            type="damper_viscous",
            direction=1,
            gap=0.0,
            nm=1,
            k_el=k / 1000,
            cd=damping_coefficient(c, "kN/(m/s)^a", "kN/(mm/s)^a", a),
            alpha=a,
        )
        element["nodes"] = nodes
        locations[tag]["nodes"] = nodes
        reference.update(
            nodes=nodes,
            K_kN_m=k,
            Cd_kN_s_m_alpha=c,
            alpha=a,
            studio_device=card,
            source_provenance={
                "native_assignment_sha256": digest,
                "parameters": values,
            },
        )
        if portable:
            (mid,) = element["material_ids"]
            if (
                material[mid]["type"] != "ViscousDamper"
                or mid != reference["portable_material_tag"]
            ):
                raise ValueError(f"Studio device {tag} has a different material slot")
            material[mid].update(K_el=k, Cd=c, alpha=a, LGap=0.0, NM=1)
        else:
            element["device"] = card
    if portable:
        meta = project["meta"]
        meta["name"] = name
        meta["description"] = name + ". " + meta["description"]
    else:
        project["title"] = name
    evidence.update(
        native_device_assignment_sha256=digest,
        fvd_review_only=True,
        taylor_bound="Current native M6 inverted V research assignment",
    )


def _publish_file(path, raw):
    if path.resolve() != path.absolute():
        raise ValueError("Redirected Studio review file")
    try:
        with stage_new_report_bundle(path.parent, (path.name,)) as (_, staged):
            (staged / path.name).write_bytes(raw)
    except FileExistsError:
        if sha256(raw).hexdigest() != view.digest(path):
            raise ValueError("Existing Studio review copy has changed")


def publish(folder):
    """Stage two new review copies and switch the direct GUI link after verification."""
    folder = folder.resolve()
    base = view.fitted_root(view.DEST)
    if base is None or not folder.is_relative_to((base / "Inverted").resolve()):
        raise ValueError("Select a checked native M6 inverted V run under Fitted_Kobe")
    page, sources = view.review_paths(short=True)
    model = view.read(view.REF / "Studio.json")["model"]
    plan, legs, digest = device_assignment(folder, model)
    ready = {}
    for ext, item in sources.items():
        source = Path(item["file"])
        evidence_path = source.with_suffix(".materials.json")
        project, evidence = view.read(source), view.read(evidence_path)
        if (
            evidence["model_sha256"] != model
            or evidence["studio_project_sha256"] != item["sha256"]
        ):
            raise ValueError("Studio source review receipt changed")
        adapt(project, evidence, legs, digest, portable=ext == ".osmodel")
        edition = "Portable" if ext == ".osmodel" else "Installed"
        target = page.parent / f"M6_IV_{edition}_{digest[:10]}{ext}"
        evidence_target = target.with_suffix(".materials.json")
        if (
            max(len(str(p).encode("utf-16-le")) for p in (target, evidence_target))
            >= 520
        ):
            raise ValueError("Current Studio review path exceeds the Windows limit")
        raw = json.dumps(project, ensure_ascii=False, allow_nan=False).encode("utf-8")
        checksum = sha256(raw).hexdigest()
        evidence.update(
            studio_project_sha256=checksum, selection_sha256=plan["selection_sha256"]
        )
        _publish_file(target, raw)
        sidecar = json.dumps(evidence, ensure_ascii=False, allow_nan=False).encode(
            "utf-8"
        )
        _publish_file(evidence_target, sidecar)
        ready[ext] = {
            "file": str(target),
            "sha256": checksum,
            "materials_sha256": sha256(sidecar).hexdigest(),
        }
    receipt = view.REF / view.CURRENT_STUDIO
    if receipt.resolve() != receipt.absolute():
        raise ValueError("Redirected Studio selection receipt")
    atomic_json(receipt, {"page": str(page), "model": model, "projects": ready})
    return ready


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder",
        type=Path,
        help="Native run folder with its trial and assembly receipts",
    )
    args = parser.parse_args()
    for item in publish(args.folder).values():
        print(item["file"])
