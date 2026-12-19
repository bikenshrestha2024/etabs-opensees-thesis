"""Find an existing direct ETABS 1.DL+LL extraction and derive ETABS_NATIVE_FULL_GRAVITY.json from it, without inventing any value.

[REF docs/source/components/gravity/native_reference_select.py.md]
[REF docs/source/components/gravity/native_edges.py.md]

The wall-edge solver needs a verified native ETABS 1.0D+1.0L reference. ``gravity_etabs_direct`` already writes ``etabs_gravity.json``
(schema ETABS_GRAVITY_DIRECT_V1) from a live ETABS session. This module only re-labels such a file when every identity and completeness
condition already recorded inside it holds; it never creates ETABS numbers, never overwrites an existing reference, and refuses when ETABS
was solved in the original EDB (not a separate identical-bytes copy). Units: kN, m. Not engineering acceptance.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from components.gravity.native_edges import PROJECT_INPUTS, REFERENCE_NAME, _native_reference
from components.shared.file_hashing import sha256_file

SCHEMA = "ETABS_GRAVITY_DIRECT_V1"
CASE = "1. DL + LL"
COPY_STATUS = "IDENTICAL_EDB_BYTES_WORKING_COPY"


def derive_reference(extraction: dict, source_json_sha256: str) -> dict:
    """Return the native-reference dict for a direct ETABS extraction, or raise ValueError naming the first failed condition.

    Only existing fields are mapped: source_model_edb -> original_source_edb, source_model_edb_sha256 -> original_source_edb_sha256 and
    model_identity_status == IDENTICAL_EDB_BYTES_WORKING_COPY -> solved_in_separate_verified_copy. [REF docs/source/components/gravity/native_edges.py.md]
    """
    if extraction.get("schema") != SCHEMA:
        raise ValueError(f"not a {SCHEMA} extraction")
    if extraction.get("case") != CASE:
        raise ValueError(f"case is {extraction.get('case')!r}, not {CASE!r}")
    definition = extraction.get("case_definition") or []
    if len(definition) != 2 or {r.get("name"): r.get("factor") for r in definition} != {"Dead": 1.0, "Live": 1.0}:
        raise ValueError("case definition is not exactly Dead 1.0 + Live 1.0")
    if extraction.get("matched_edb_identity") is not True:
        raise ValueError("ETABS model identity was not matched to the source EDB")
    if extraction.get("model_identity_status") != COPY_STATUS:
        raise ValueError(f"model identity is {extraction.get('model_identity_status')!r}; a separate identical-bytes working copy is required")
    summary = extraction.get("summary") or {}
    if summary.get("data_complete") is not True or summary.get("additive_check") is not True:
        raise ValueError("extraction is incomplete or its case sum is not additive")
    if not extraction.get("joint_reactions"):
        raise ValueError("extraction has no joint reactions")
    edb, sha = extraction.get("source_model_edb"), extraction.get("source_model_edb_sha256")
    if not edb or not sha:
        raise ValueError("source EDB path or SHA256 missing")
    out = {k: v for k, v in extraction.items()}
    out.update(original_source_edb=edb, original_source_edb_sha256=sha, solved_in_separate_verified_copy=True,
               derived_from_sha256=source_json_sha256,
               derivation_note="Re-labelled from an existing ETABS_GRAVITY_DIRECT_V1 extraction; no ETABS value was created or changed.")
    return out


def find_candidates(project) -> list:
    """Existing extraction files under the project (newest first): 02_GRAVITY/RUNS/**/etabs_gravity.json. [REF docs/source/components/gravity/native_reference_select.py.md]"""
    root = Path(project) / "02_GRAVITY"
    return sorted(root.rglob("etabs_gravity.json"), key=lambda p: p.stat().st_mtime, reverse=True) if root.is_dir() else []


def select_and_write(project, expected_source_edb_sha256: str | None = None) -> dict:
    """Pick the newest valid extraction and write ETABS_NATIVE_FULL_GRAVITY.json into the project's verified-edge inputs folder.

    Refuses if the reference already exists, if no candidate passes, or if the source EDB on disk no longer matches. Returns the chosen source,
    the written path and the reasons other candidates were skipped. [REF docs/source/components/gravity/native_reference_select.py.md]
    """
    target = Path(project) / PROJECT_INPUTS / REFERENCE_NAME
    if target.exists():
        raise ValueError(f"{target} already exists; it is never overwritten")
    skipped = {}
    for cand in find_candidates(project):
        try:
            data = json.loads(cand.read_text(encoding="utf-8"))
            derived = derive_reference(data, sha256_file(cand))
            if expected_source_edb_sha256 and derived["original_source_edb_sha256"] != expected_source_edb_sha256:
                raise ValueError("extraction belongs to a different source EDB")
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            skipped[str(cand)] = str(exc)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_text(json.dumps(derived, indent=2), encoding="utf-8")
        try:
            _native_reference(tmp)  # same gate the solver applies, including the EDB hash on disk
        except (ValueError, OSError) as exc:
            tmp.unlink()
            skipped[str(cand)] = str(exc)
            continue
        os.replace(tmp, target)
        return dict(source=str(cand), written=str(target), skipped=skipped)
    raise ValueError("no valid ETABS 1.DL+LL extraction found; run the direct ETABS comparison on a separate identical-bytes working copy. "
                     f"Skipped: {skipped}")


def main(argv=None):
    """[REF docs/source/components/gravity/native_reference_select.py.md] Command line for ``select_and_write``."""
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True, type=Path, help="ETABS transfer root, e.g. D:\\Thesis Opensees\\ETABS 12-10-2026")
    ap.add_argument("--expected-source-edb-sha256")
    o = ap.parse_args(argv)
    print(json.dumps(select_and_write(o.project, o.expected_source_edb_sha256), indent=2))


if __name__ == "__main__":
    main()
