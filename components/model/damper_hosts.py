"""Steel braces that a damped layout replaces with fluid viscous dampers.

[REF docs/source/components/model/damper_hosts.py.md]

A converted damped layout still lists the source steel braces, because the dampers use their bays.
A fluid viscous damper has no static stiffness, so an elastic gravity, modal, ESM, MRSM or linear
history model must leave these braces out. Their weight and mass stay in the nodal loads.
"""
from __future__ import annotations

import json
from pathlib import Path

REVIEW_NAME = "Inverted_V_Review.json"
AUTO, KEEP = "AUTO", "KEEP"


def review_path(folder, model_sha256):
    """Where the Studio saves the damper sizing review. [REF docs/source/components/model/damper_hosts.py.md]"""
    return Path(folder) / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio" / model_sha256 / REVIEW_NAME


def find_hosts(folder, *, model_sha256, config_sha256, layout):
    """Return the status and source frame names of the braces replaced by dampers.

    [REF docs/source/components/model/damper_hosts.py.md]
    """
    if not (layout or {}).get("damped"):
        return dict(status="NOT_A_DAMPED_LAYOUT", frames=[])
    path = review_path(folder, model_sha256)
    if not path.is_file():
        return dict(status="KEPT_NO_SIZING_REVIEW", frames=[])
    review = json.loads(path.read_bytes())
    identity = review.get("identity", {})
    if (identity.get("model_sha256"), identity.get("config_sha256")) != (model_sha256, config_sha256):
        return dict(status="KEPT_REVIEW_IS_FOR_ANOTHER_MODEL", frames=[])
    frames = sorted({str(leg["source_frame"]) for leg in review.get("proposed", [])})
    return dict(status="OMITTED" if frames else "KEPT_NO_LEGS_IN_REVIEW", frames=frames)


def resolve(folder, data, config, selection, *, model_sha256, config_sha256):
    """Turn the builder argument into source frame names and check that each one is a brace.

    ``selection`` is ``AUTO``, ``KEEP`` or the list returned by :func:`find_hosts` for a staged copy.
    [REF docs/source/components/model/damper_hosts.py.md]
    """
    layout = config.get("outrigger_layout")
    if selection == KEEP:
        return dict(status="KEPT_BY_CALLER", frames=[])
    if selection == AUTO:
        found = find_hosts(folder, model_sha256=model_sha256, config_sha256=config_sha256, layout=layout)
    else:
        frames = sorted(map(str, selection))
        found = dict(status="OMITTED" if frames else "KEPT_BY_CALLER", frames=frames)
    braces = {str(f["object"]) for f in data["frames"] if f["category"] == "BRACE"}
    wrong = sorted(set(found["frames"]) - braces)
    if wrong:
        raise ValueError("Damper hosts must be steel braces of this model: " + ", ".join(wrong))
    if found["status"].startswith("KEPT_NO") or found["status"].startswith("KEPT_REVIEW"):
        print("[DAMPER HOSTS] WARNING: this damped layout has no current damper sizing review, so its steel braces "
              "stay in the elastic model and it is too stiff. Save the sizing review first.", flush=True)
    elif found["frames"]:
        print(f"[DAMPER HOSTS] {len(found['frames'])} steel braces left out. Dampers add no static stiffness.", flush=True)
    return found


def require_hosts(folder, *, model_sha256, config_sha256, layout):
    """Stop when a damped layout would keep the braces that its dampers replace.

    [REF docs/source/components/model/damper_hosts.py.md]
    """
    found = find_hosts(folder, model_sha256=model_sha256, config_sha256=config_sha256, layout=layout)
    if found["status"].startswith("KEPT"):
        raise ValueError("This damped layout has no current damper sizing review, so its steel braces would stay in "
                         f"the elastic model ({found['status']}). Save the sizing review first.")
    return found


def trial_hosts(folder, model, config, settings):
    """[REF docs/source/components/model/damper_hosts.py.md]"""
    layout = settings.get("outrigger_layout") or {}
    if not settings.get("core_trial"):
        return []
    name = layout.get("variant")
    expected = {"M2": 20, "M4": 20, "M6": 40}.get(name, 0)
    found = require_hosts(folder, model_sha256=model, config_sha256=config, layout=layout)
    if len(found["frames"]) != expected:
        raise ValueError(f"{name} needs {expected} distinct inverted-V host frames in this core trial.")
    return found["frames"]


def hosts_for_case(case):
    """Host frames of a loaded Studio case, for callers that build from a staged copy.

    [REF docs/source/components/model/damper_hosts.py.md]
    """
    layout = json.loads(case.config_path.read_bytes()).get("outrigger_layout")
    return find_hosts(case.root, model_sha256=case.model_sha256, config_sha256=case.config_sha256, layout=layout)["frames"]
