"""User-entered NBC 105:2025 project site file for the output folder.

[REF docs/source/components/nbc105/project_site.py.md]
District, municipality, zoning factor Z, soil type and importance factor are
project decisions. They are typed once by the user, validated against the
clause 4 ranges and saved as ``NBC105_Project_Site.json`` in the chosen output
folder, so the clause calculator and the ESM tool can reuse them. Nothing here
looks values up or guesses them; a saved soil type is the user's entry and is
not a site classification (clause 4.1.3.1 needs Vs,30 above 40 m).
"""
from __future__ import annotations

import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SITE_FILE_NAME = "NBC105_Project_Site.json"
SITE_SCHEMA = "NBC105_PROJECT_SITE_V1"
SOIL_TYPES = ("A", "B", "C", "D", "E")
_SOIL_NOTE = ("entered by the user; not a site classification: NBC 105:2025 "
              "4.1.3.1 requires Vs,30 for buildings higher than 40 m")


def _clean_text(value):
    return "" if value is None else str(value).strip()


def _validated(values):
    """Return a normalized site dict or raise ValueError naming the field."""
    from components.nbc105.clause_04_seismic_hazard import validate_zoning_factor
    municipality = _clean_text(values.get("municipality"))
    if not municipality:
        raise ValueError("municipality is required")
    try:
        z = validate_zoning_factor(values.get("z"))
    except (TypeError, ValueError) as exc:
        raise ValueError("z: " + str(exc)) from exc
    soil = _clean_text(values.get("soil")).upper()
    if soil not in SOIL_TYPES:
        raise ValueError("soil must be one of " + ", ".join(SOIL_TYPES))
    try:
        importance = float(values.get("importance_factor_i"))
    except (TypeError, ValueError) as exc:
        raise ValueError("importance_factor_i must be a number") from exc
    if not math.isfinite(importance) or importance <= 0:
        raise ValueError("importance_factor_i must be finite and positive")
    return {"district": _clean_text(values.get("district")),
            "municipality": municipality,
            "ward": _clean_text(values.get("ward")),
            "z": z, "soil": soil, "importance_factor_i": importance,
            "z_source": _clean_text(values.get("z_source"))}


def save_project_site(folder, *, district="", municipality, ward="", z, soil,
                      importance_factor_i, z_source=""):
    """Validate and atomically write the site file; return its path.

    [REF docs/source/components/nbc105/project_site.py.md]
    Raises ValueError before touching the disk if any value is invalid.
    """
    site = _validated(dict(district=district, municipality=municipality, ward=ward,
                           z=z, soil=soil, importance_factor_i=importance_factor_i,
                           z_source=z_source))
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    document = {"schema": SITE_SCHEMA, "entered_by": "user",
                "saved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                **site}
    target = root / SITE_FILE_NAME
    handle, temp_name = tempfile.mkstemp(prefix=".site_", suffix=".tmp", dir=root)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(document, stream, indent=2, allow_nan=False)
        os.replace(temp_name, target)
    except BaseException:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
        raise
    return target


def read_project_site(folder):
    """Return the validated site dict, ``None`` if absent, ValueError if bad.

    [REF docs/source/components/nbc105/project_site.py.md]
    """
    path = Path(folder) / SITE_FILE_NAME
    if not path.is_file():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(SITE_FILE_NAME + " could not be read: " + str(exc)) from exc
    if not isinstance(document, dict) or document.get("schema") != SITE_SCHEMA:
        raise ValueError(SITE_FILE_NAME + " has an unsupported schema")
    return _validated(document)


def site_context(site, folder=None):
    """Context entries (as in ``project_prefill``) for the saved site values.

    [REF docs/source/components/nbc105/project_site.py.md]
    Blank district or ward are left out rather than invented.
    """
    source = SITE_FILE_NAME + " (user-entered)"
    entries = {
        "municipality": (site["municipality"], "project site as entered"),
        "z": (site["z"], "zoning factor as entered (4.1.4, Annex C); not re-verified here"),
        "soil": (site["soil"], _SOIL_NOTE),
        "importance_factor_i": (site["importance_factor_i"],
                                "importance factor as entered (4.1.5, Table 4-4)"),
    }
    if site.get("district"):
        entries["district"] = (site["district"], "project site as entered")
    if site.get("ward"):
        entries["ward"] = (site["ward"], "project site as entered")
    return {name: {"value": value, "source": source, "note": note}
            for name, (value, note) in entries.items()}
