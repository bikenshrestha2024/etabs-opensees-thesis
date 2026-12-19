"""Show and check FVD device overrides next to an assembled case in OpenSees Studio.

[REF docs/source/components/ui/opensees_studio_fvd.py.md]
Read-only. The Studio viewport draws a device diagonal as an ordinary line; this module only adds the saved device law
(Cd, K, alpha, review/active flags) to the assignment inspector and verifies that every override names a real BRACE
diagonal of the assembled model. It runs no solver and creates no device.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

OVERRIDES_FILE = "OpenSees_Element_Overrides_V125.json"
FVD_TARGET = "FVD_MAXWELL"


def _object_id(key):
    kind, _, ident = str(key).partition(":")
    return (kind, ident)


def load_fvd_overrides(root):
    """Return {source object id: parameter dict} for FVD entries, or {} when no override file is present.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    path = Path(root) / OVERRIDES_FILE
    if path.is_symlink():
        raise ValueError("Linked device override file refused")
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    result = {}
    for key, item in (data.get("assignments") or {}).items():
        kind, ident = _object_id(key)
        if kind == "FRAME" and isinstance(item, dict) and item.get("target") == FVD_TARGET:
            p = dict(item.get("parameters") or {})
            p["_citation"] = item.get("citation")
            p["_status"] = item.get("status")
            p["_active_file"] = bool(data.get("active"))
            result[ident] = p
    return result


def describe_fvd(record, overrides):
    """Inspector block for one frame record; None when the element has no FVD override.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    p = overrides.get(str(record.get("object")))
    if p is None:
        return None
    return {
        "Device law": "Maxwell: spring K in series with dashpot F = Cd*|v|^alpha*sgn(v) (OpenSees ViscousDamper in twoNodeLink)",
        "Cd (kN s/m)": p.get("Cd"), "K (kN/m)": p.get("K"), "alpha": p.get("alpha"),
        "weight_reviewed": p.get("weight_reviewed"), "override file active": p.get("_active_file"),
        "citation": p.get("_citation"), "status": p.get("_status"),
        "note": "Display only. Studio draws this as a line; check force-velocity in the thesis analysis windows.",
    }


def check_fvd_integration(payload, overrides):
    """Verify overrides against the assembled model. Returns {'ok': bool, 'problems': [...], 'devices': n}.

    [REF docs/source/components/ui/opensees_studio_fvd.py.md]
    """
    problems = []
    braces = {str(f.get("object")): f for f in payload.get("frames", []) if f.get("category") == "BRACE"}
    for ident, p in overrides.items():
        if ident not in braces:
            problems.append(f"FRAME:{ident} is not a BRACE diagonal of the assembled model")
        for key in ("Cd", "K", "alpha"):
            v = p.get(key)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
                problems.append(f"FRAME:{ident} parameter {key} is missing or not a positive finite number")
        if p.get("alpha") is not None and isinstance(p.get("alpha"), (int, float)) and p["alpha"] > 1.0 + 1e-12:
            problems.append(f"FRAME:{ident} alpha {p['alpha']} is above the literature bracket 1.0")
        if p.get("_active_file") and p.get("weight_reviewed") is not True:
            problems.append(f"FRAME:{ident} is active but weight_reviewed is not True")
    return {"ok": not problems, "problems": problems, "devices": len(overrides)}
