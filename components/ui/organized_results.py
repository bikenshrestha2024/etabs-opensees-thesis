"""Non-destructive per-module result snapshot and review ZIP publisher.

[REF docs/source/components/ui/organized_results.py.md]
Does not move active solver results: legacy paths, case registries and historical
reports remain readable. Snapshot copies are organized under one dated root.
The package is evidence for debugging, not structural-design certification.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from components.inputs.export_mirror import is_linked_path
from components.inputs.output_contract import safe_component, stage_new_review_archives
from components.inputs.review_zip_paths import ensure_review_zip_directory

MODULES = ("Model", "Gravity", "ESM", "Modal", "MRSM", "LinearTH", "NonlinearTH", "Comparisons", "Unclassified")
SKIP_DIRS = {
    "Organized_Results", "REVIEW_SNAPSHOTS", "Seismic_Review_Packages", "Gravity_Evidence_Upload",
    "00_SOURCE_MANIFEST", "01_ETABS_EXPORT", "09_SOFTWARE_DIAGNOSTICS",
    "90_UPLOAD_PACKAGES", "REVIEW_MAIN", "07_EXPORT_ZIP", "ZIP_Exports", "__pycache__", ".git", ".pytest_cache",
}
# Review archives are not authoritative-source backups. Source workbooks and
# private manifests must be supplied separately only with explicit approval.
SKIP_PRIVATE_NAMES = {"project_sources.private.json", "gravity_evidence_manifest.json",
                      "project_context.json"}
PRIVATE_WORKBOOK_MARKERS = ("original", "etabs_full_table", "source_workbook",
                            "full_export", "source_etabs")
SKIP_EXT = {".edb", ".bak", ".lock", ".tmp", ".pyc"}
SKIP_SUFFIXES = (".processing.json", ".processing.log", ".tmp")
METHOD_MARKERS = {
    "Model": ("mesh_04", "mesh_08", "mesh_16", "element_connectivity", "model_config"),
    "Gravity": ("gravity", "joint_weight", "load_path", "support_reaction",
                "slab_self_weight", "clear_beam", "foundation_reaction"),
    "ESM": ("esm", "equivalent_static", "nbc105", "rayleigh_preliminary",
            "input_sync", "aw_reconciliation", "etabs_linked"),
    "Modal": ("modal", "eigen", "mass_participation"),
    "MRSM": ("mrsm", "response_spectrum", "cqc", "spectrum"),
    "LinearTH": ("linear_time_history", "linear_th", "ltha", "lth_"),
    "NonlinearTH": ("nonlinear_time_history", "nonlinear_th", "nltha", "nth_"),
    "Comparisons": ("etabs_comparison", "etabs_opensees_equivalence",
                    "case_comparison", "equivalence", "comparison"),
}
_MRSM_CASE = re.compile(r"(?:^|_)(ULS|SLS)_([XY])_(E0|Eplus|Eminus)(?=[_.]|$)",
                       re.IGNORECASE)


def _mrsm_review_path(relative, module):
    """Map one saved MRSM run to review paths, preserving case and file identity."""
    rel = Path(relative)
    if module == "Comparisons":
        return module, Path(module) / rel
    if rel.parts[0].casefold() == "00_processing_metadata":
        return "MRSM", Path("MRSM", "06_REVIEW", "Processing", *rel.parts[1:])
    if len(rel.parts) == 1:
        case = _MRSM_CASE.search(rel.name)
        if case:
            state, axis, ecc = case.groups()
            eccentricity = {"e0": "E0", "eplus": "Eplus", "eminus": "Eminus"}[ecc.lower()]
            return "MRSM", Path("MRSM", "02_RESULTS", state.upper(), axis.upper(),
                                eccentricity, rel.name)
        if module not in ("Modal", "Gravity"):
            section = {".xlsx": "03_EXCEL", ".png": "04_FIGURES",
                       ".pdf": "04_FIGURES"}.get(rel.suffix.lower(), "02_RESULTS")
            return "MRSM", Path("MRSM", section, rel.name)
    return module, Path(module) / rel


def publish_mrsm_review(results_root, *, destination_parent=None):
    """Publish one organized, locally saved review bundle for a selected MRSM run.

    [REF docs/source/components/ui/organized_results.py.md]
    """
    from components.inputs.output_layout import mrsm_review_selection

    root, _ = mrsm_review_selection(results_root)
    if not (root / "MRSM_Results_V132.json").is_file():
        raise FileNotFoundError("No saved MRSM_Results_V132.json in " + str(root))
    if destination_parent is None and root.name == "02_RESULTS" and (root.parent / "06_REVIEW").is_dir():
        destination_parent = root.parent / "06_REVIEW" / "Organized_Results"
    return publish_organized_results(root, destination_parent=destination_parent,
                                     bundle_name="MRSM_RUN", mrsm_case_layout=True)


def _refuse_linked_chain(path):
    """Refuse path redirection through selected roots, parents or latest links."""
    selected=Path(path).expanduser()
    absolute = selected.absolute()
    if any(is_linked_path(item) for item in (absolute, *absolute.parents)):
        raise ValueError("Refusing linked organized-result source/output path")
    return selected


def sha256(path):
    """[REF docs/source/components/ui/organized_results.py.md] Hash saved evidence exactly."""
    from components.shared.file_hashing import sha256_file
    return sha256_file(path)


def classify(path, relative=None):
    """[REF docs/source/components/ui/organized_results.py.md] Classify stored outputs, not science."""
    p = Path(relative or path)
    parts = [part.casefold() for part in p.parts]
    name = p.name.casefold()
    # First classify explicit full stage names, never guess an NLTHA result
    # from the shorter "ltha" substring. Historical aliases remain readable.
    stage_owner = {
        "02_model": "Model", "02_gravity": "Gravity",
        "03_esm": "ESM", "04_modal": "Modal", "05_mrsm": "MRSM",
        "06_linear_time_history": "LinearTH", "06_linear_th": "LinearTH",
        "07_nonlinear_time_history": "NonlinearTH",
        "07_nonlinear_th": "NonlinearTH",
        "08_etabs_comparisons": "Comparisons",
    }
    for part in parts[:-1]:
        if part in stage_owner:
            return stage_owner[part]
    if "02_model" in parts:
        return "Model"
    if any(x in ("07_nonlinear_time_history", "07_nonlinear_th") for x in parts):
        return "NonlinearTH"
    if any(x in ("06_linear_time_history", "06_linear_th") for x in parts):
        return "LinearTH"
    # Folder membership overrides filename where possible; this keeps an
    # ETABS comparison within its own Comparison folder, not the ESM bundle.
    if any(x.startswith(("etabs_comparison", "gravity_case_comparison",
                         "gravity_wall_base_comparison")) for x in parts[:-1]):
        return "Comparisons"
    # Nested modal caches within MRSM case folders remain modal evidence.
    if any(x.startswith(("modal_", "modal-")) for x in parts[:-1]):
        return "Modal"
    if any(x.startswith(("mrsm_", "mrsm-")) for x in parts[:-1]):
        return "MRSM"
    if any(x.startswith(("gravity_", "gravity-")) for x in parts[:-1]):
        return "Gravity"
    if any(x.startswith(("etabs_linked_esm", "aw_reconciliation", "nbc105_input_sync"))
           for x in parts[:-1]):
        return "ESM"
    # Comparison needs priority for explicitly labelled evidence files.
    if any(x in name for x in METHOD_MARKERS["Comparisons"]):
        return "Comparisons"
    for module in ("NonlinearTH", "LinearTH", "MRSM", "Modal", "Gravity", "ESM", "Model"):
        if any(x in name for x in METHOD_MARKERS[module]):
            return module
    return "Unclassified"


def _walk(root, *, destination, excluded_roots=()):
    root = Path(root).resolve()
    destination = Path(destination).resolve()
    excluded = tuple(Path(p).resolve() for p in excluded_roots)
    for parent, dirs, names in os.walk(root, followlinks=False):
        here = Path(parent)
        dirs[:] = sorted(d for d in dirs
                         if d not in SKIP_DIRS and
                         not is_linked_path(here / d) and
                         (here / d).resolve() != destination and
                         destination not in (here / d).resolve().parents and
                         not any((here / d).resolve() == blocked or
                                 blocked in (here / d).resolve().parents
                                 for blocked in excluded))
        for name in sorted(names):
            path = here / name
            if is_linked_path(path) or not path.is_file():
                continue
            lowered = name.casefold()
            if path.suffix.casefold() in SKIP_EXT or lowered.endswith(SKIP_SUFFIXES):
                continue
            if lowered in SKIP_PRIVATE_NAMES or ".private." in lowered:
                continue
            if path.suffix.casefold() in (".xlsx", ".xls", ".xlsm") and any(
                    token in lowered for token in PRIVATE_WORKBOOK_MARKERS):
                continue
            # Avoid recursively packaging ZIPs and old generated archives.
            if path.suffix.casefold() == ".zip":
                continue
            yield path, path.relative_to(root)


def _write_organized_archive(target, manifest, readme, snapshot, original_entries):
    metadata = {
        "EVIDENCE_MANIFEST.json": json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8"),
        "README_FIRST.txt": readme,
    }
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6, allowZip64=True) as archive:
        for name, payload in metadata.items():
            archive.writestr(name, payload)
        if original_entries is None:
            for entry in manifest["entries"]:
                archive.write(snapshot / entry["snapshot"], entry["snapshot"])
        else:
            for entry in original_entries:
                path = _refuse_linked_chain(entry["source"])
                if sha256(path) != entry["sha256"]:
                    raise OSError("Source mutated before ZIP: " + str(path))
                archive.write(path, entry["snapshot"])
                if sha256(path) != entry["sha256"]:
                    raise OSError("Source mutated during ZIP: " + str(path))

    with zipfile.ZipFile(target) as archive:
        expected = {*metadata, *(entry["snapshot"] for entry in manifest["entries"])}
        names = archive.namelist()
        if len(names) != len(expected) or set(names) != expected:
            raise OSError("Review ZIP members do not match the manifest")
        for name, payload in metadata.items():
            if archive.read(name) != payload:
                raise OSError("Review ZIP metadata mismatch: " + name)
        for entry in manifest["entries"]:
            name = entry["snapshot"]
            if archive.getinfo(name).file_size != entry["bytes"]:
                raise OSError("Review ZIP member size mismatch: " + name)
            with archive.open(name) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
                    raise OSError("Review ZIP member digest mismatch: " + name)


def publish_organized_results(results_root, *, gravity_root=None,
                              include_unclassified=True, destination_parent=None,
                              selected_modules=None, bundle_name="ALL_MODULES",
                              mrsm_case_layout=False, archive_only=False,
                              archive_destination=None):
    """[REF docs/source/components/ui/organized_results.py.md] Create dated folder and ZIPs.

    results_root is the existing source/model/state output folder (e.g. ULS...).
    An optional gravity_root includes the independently selected gravity GUI
    output if it lives elsewhere. Do not recurse through earlier snapshots.
    """
    root = _refuse_linked_chain(results_root).resolve()
    if not root.is_dir():
        raise FileNotFoundError("Selected analysis result directory does not exist: " + str(root))
    allowed = frozenset(selected_modules) if selected_modules is not None else None
    if allowed is not None and (not allowed or not allowed.issubset(MODULES)):
        raise ValueError("Unknown or empty selected modules")
    roots = [("Analysis", root)]
    if gravity_root:
        grav = _refuse_linked_chain(gravity_root).resolve()
        if not grav.is_dir():
            raise FileNotFoundError("Selected gravity output root missing: " + str(grav))
        if grav != root and grav not in root.parents and root not in grav.parents:
            roots.append(("GravityGUI", grav))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    parent = (_refuse_linked_chain(destination_parent).resolve()
              if destination_parent else root / "Organized_Results")
    _refuse_linked_chain(parent)
    _refuse_linked_chain(parent / "LATEST_ORGANIZED_RESULT.txt")
    if parent == root:
        raise ValueError("Destination parent may not be the source results root")
    if parent in root.parents:
        raise ValueError("Destination parent cannot be an ancestor of the source results root")
    bundle_name = safe_component(bundle_name)
    if bundle_name.casefold() in {module.casefold() for module in MODULES}:
        raise ValueError("Bundle name conflicts with a module archive: " + bundle_name)
    destination = parent / stamp
    manifest = {
        "schema": "thesis-module-evidence-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "original_results_root": str(root),
        "gravity_output_root": str(roots[1][1]) if len(roots) > 1 else None,
        "status": "OUTPUT_INDEX_NOT_ENGINEERING_ACCEPTANCE",
        "archive_only_no_extracted_copies": bool(archive_only),
        "entries": [], "skipped": [], "modules": {}, "source_sha256": {},
    }
    planned = set()
    for source_label, source_root in roots:
        for path, rel in _walk(source_root, destination=destination,
                               excluded_roots=(parent,) if parent != root else ()):
            module = classify(path, rel)
            if source_label == "GravityGUI" and module == "Unclassified":
                module = "Gravity"
            if mrsm_case_layout and source_label == "Analysis":
                module, snapshot = _mrsm_review_path(rel, module)
            else:
                snapshot = Path(module, source_label) / rel
            if allowed is not None and module not in allowed:
                manifest["skipped"].append({"source": str(path), "reason": "MODULE_NOT_SELECTED", "module": module})
                continue
            if module == "Unclassified" and not include_unclassified:
                manifest["skipped"].append({
                    "source": str(path), "reason": "UNCLASSIFIED_NOT_INCLUDED"})
                continue
            key = snapshot.as_posix().casefold()
            if key in planned:
                raise ValueError("Organized review destinations collide: " + str(snapshot))
            planned.add(key)
            _refuse_linked_chain(path)
            manifest["entries"].append({
                "module": module, "source": str(path),
                "snapshot": snapshot.as_posix(),
                "bytes": path.stat().st_size, "sha256": sha256(path),
                "source_root": str(source_root),
            })
    if mrsm_case_layout and root.name == "02_RESULTS":
        # Capture the actual spectrum settings, alongside the completion record.
        # Only these two exact sibling files belong to the selected run.
        for name in ("CASE_MANIFEST.json", "MRSM_Config_V132.json"):
            path = _refuse_linked_chain(root.parent / "00_INPUT_SOURCE" / name)
            if path.is_file():
                target = f"MRSM/00_INPUT_SOURCE/{name}"
                if target.casefold() in planned:
                    raise ValueError("Organized review destinations collide: " + target)
                manifest["entries"].append({
                    "module": "MRSM", "source": str(path), "snapshot": target,
                    "bytes": path.stat().st_size, "sha256": sha256(path),
                    "source_root": str(root.parent),
                })
    if not manifest["entries"]:
        raise ValueError("No classifiable saved results. No ZIPs generated; check module output roots.")
    if mrsm_case_layout:
        retained = {}
        duplicate_paths = []
        for item in manifest["entries"]:
            key = (item["module"], Path(item["snapshot"]).suffix.casefold(),
                   item["bytes"], item["sha256"])
            existing = retained.setdefault(key, item)
            if existing is not item:
                duplicate_paths.append({
                    "snapshot": item["snapshot"], "same_content_as": existing["snapshot"],
                    "sha256": item["sha256"],
                })
        manifest["entries"] = list(retained.values())
        manifest["duplicate_paths"] = duplicate_paths
    counts = {module: sum(x["module"] == module for x in manifest["entries"])
              for module in MODULES}
    manifest["modules"] = counts
    manifest["file_count"] = len(manifest["entries"])
    # The full, absolute-path evidence manifest stays LOCAL. Every upload ZIP
    # receives a path-redacted variant with the same SHA and relative snapshot
    # identities. This does not scan payloads for embedded secrets.
    upload_manifest = dict(manifest)
    upload_manifest["original_results_root"] = "<REDACTED_LOCAL_PATH>"
    upload_manifest["gravity_output_root"] = (
        "<REDACTED_LOCAL_PATH>" if manifest["gravity_output_root"] else None)
    upload_manifest["source_sha256"] = {}
    upload_manifest["source_path_policy"] = "LOCAL_PATHS_REDACTED_FOR_UPLOAD_ZIP"
    upload_manifest["entries"] = [
        dict(entry, source="<REDACTED_LOCAL_PATH>",
             source_root="<REDACTED_LOCAL_PATH>")
        for entry in manifest["entries"]
    ]
    upload_manifest["skipped"] = [
        dict(item, source="<REDACTED_LOCAL_PATH>" if "source" in item
             else item.get("source"))
        for item in manifest["skipped"]
    ]
    archive_entries = {}
    if not mrsm_case_layout and not archive_only:
        for module in MODULES:
            if counts[module]:
                archive_entries[module] = [
                    entry for entry in upload_manifest["entries"] if entry["module"] == module
                ]
    archive_entries[bundle_name] = upload_manifest["entries"]
    zipdir = ensure_review_zip_directory(archive_destination or root)
    targets = {name: zipdir / f"{name}_{stamp}_Review_UPLOAD.zip" for name in archive_entries}
    archives = {name: str(path) for name, path in targets.items()}
    manifest_file = destination / "EVIDENCE_MANIFEST.json"
    with stage_new_review_archives(
        destination, zipdir, (path.name for path in targets.values()),
    ) as (snapshot, staged_zips):
        if not archive_only:
            for entry in manifest["entries"]:
                original = _refuse_linked_chain(entry["source"])
                copy = snapshot / entry["snapshot"]
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, copy)
                if sha256(copy) != entry["sha256"] or sha256(original) != entry["sha256"]:
                    raise OSError("Source or snapshot changed during copy: " + str(original))
        (snapshot / manifest_file.name).write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        readme = snapshot / "README_FIRST.txt"
        readme.write_text(
            "THESIS ANALYSIS OUTPUT SNAPSHOT\n"
            + ("MRSM case files: MRSM/02_RESULTS/<state>/<axis>/<eccentricity>.\n"
               "Workbooks: MRSM/03_EXCEL. Figures: MRSM/04_FIGURES.\n"
               "Modal evidence, gravity inputs and ETABS comparisons have dedicated folders.\n"
               if mrsm_case_layout else
               "Folders: Model, Gravity, ESM, Modal, MRSM, LinearTH, NonlinearTH, Comparisons, Unclassified.\n")
            +
            ("Original solver output files are UNCHANGED. Only ZIP+manifest saved; "
             "no extracted duplicate evidence tree.\n" if archive_only else
             "Original solver output files are UNCHANGED. These are verified copies.\n")
            + "The manifest links each review file to its original run path.\n"
            "Missing SLS/native ETABS output stays missing, not zero.\n"
            "Review EVIDENCE_MANIFEST.json for source path and SHA256 of every copy.\n"
            "The ZIPs are meant for sharing and debugging. They do not establish code compliance.\n",
            encoding="utf-8")
        readme_bytes = readme.read_bytes()
        for name, entries in archive_entries.items():
            subset_counts = {module: 0 for module in MODULES}
            for entry in entries:
                subset_counts[entry["module"]] += 1
            limited = dict(upload_manifest, entries=entries, file_count=len(entries),
                           modules=subset_counts)
            _write_organized_archive(
                staged_zips[targets[name].name], limited, readme_bytes,
                snapshot, manifest["entries"] if archive_only else None,
            )

    latest = parent / "LATEST_ORGANIZED_RESULT.txt"
    with tempfile.TemporaryDirectory(prefix=".loc_", dir=parent) as directory:
        staged_latest = Path(directory) / "latest"
        staged_latest.write_text(
            "FOLDER: " + str(destination) + "\n"
            "MANIFEST: " + str(manifest_file) + "\n" +
            "".join(label + "_ZIP: " + path + "\n" for label, path in archives.items()),
            encoding="utf-8")
        staged_latest.replace(_refuse_linked_chain(latest))
    return {
        "folder": str(destination), "manifest": str(manifest_file),
        "zip_files": archives, "file_count": len(manifest["entries"]),
        "module_counts": counts, "skipped_count": len(manifest["skipped"]),
        "status": manifest["status"],
    }
