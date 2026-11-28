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
_SOIL_NOTE = ("soil type adopted by the user for this research project; Vs,30 is "
              "optional here (USER_DECLARED 2026-11-21), although NBC 105:2025 4.1.3.1 "
              "requires it for design of buildings higher than 40 m")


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


def _table_4_3_note(site):
    """Report the Table 4-3 Soil D listing for the site; never override the entry."""
    from components.nbc105.clause_04_seismic_hazard import default_soil_type_d
    district, municipality = site.get("district"), site["municipality"]
    if not district:
        return ""
    ward = site.get("ward") or None
    try:
        ward_number = int(ward) if ward is not None else None
        listed = default_soil_type_d(district, municipality, ward_number)
    except ValueError:
        return ("; Table 4-3 lists some wards of this municipality as Soil Type D: "
                "enter the ward to check")
    if listed and site["soil"] != "D":
        return ("; Table 4-3 assigns Soil Type D by default to this site (4.1.3.3); "
                "the entered soil type is kept as the user's research adoption")
    return ""


def site_context(site, folder=None):
    """Context entries (as in ``project_prefill``) for the saved site values.

    [REF docs/source/components/nbc105/project_site.py.md]
    Blank district or ward are left out rather than invented.
    """
    source = SITE_FILE_NAME + " (user-entered)"
    z_note = "zoning factor as entered (4.1.4, Annex C)"
    if site.get("z_source"):
        z_note += "; source: " + site["z_source"]
    entries = {
        "municipality": (site["municipality"], "project site as entered"),
        "z": (site["z"], z_note + "; not re-verified here"),
        "soil": (site["soil"], _SOIL_NOTE + _table_4_3_note(site)),
        "importance_factor_i": (site["importance_factor_i"],
                                "importance factor as entered (4.1.5, Table 4-4)"),
    }
    if site.get("district"):
        entries["district"] = (site["district"], "project site as entered")
    if site.get("ward"):
        entries["ward"] = (site["ward"], "project site as entered")
    return {name: {"value": value, "source": source, "note": note}
            for name, (value, note) in entries.items()}


def main(argv=None):
    """Write the site file from the command line (no GUI needed); 0 on success.

    [REF docs/source/components/nbc105/project_site.py.md]
    Invalid values print the reason and return 2 without writing anything.
    """
    import argparse
    parser = argparse.ArgumentParser(
        prog="python -m components.nbc105.project_site",
        description="Save the NBC 105:2025 project site in an output folder.")
    parser.add_argument("--folder", required=True)
    parser.add_argument("--district", default="")
    parser.add_argument("--municipality", required=True)
    parser.add_argument("--ward", default="")
    parser.add_argument("--z", required=True)
    parser.add_argument("--soil", required=True)
    parser.add_argument("--importance", required=True)
    parser.add_argument("--z-source", default="")
    args = parser.parse_args(argv)
    try:
        path = save_project_site(
            args.folder, district=args.district, municipality=args.municipality,
            ward=args.ward, z=args.z, soil=args.soil,
            importance_factor_i=args.importance, z_source=args.z_source)
    except (ValueError, OSError) as exc:
        print("Project site not saved: " + str(exc))
        return 2
    print("Saved " + str(path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
