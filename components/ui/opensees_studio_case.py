"""Verify a saved thesis assembly before opening it in OpenSees Studio.

[REF docs/source/components/ui/opensees_studio_case.py.md]
"""

from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path
from components.inputs.output_layout import canonical_stage_folder, export_root_for, saved_project_v156_root
from components.inputs.project_output_layout import (
    IMPORT_COMPLETION,
    has_incomplete_import,
    require_rebuild_root,
    verify_import_completion,
)
from components.nonlinear_time_history.source_model_handoff import REQUIRED_SOURCE_FILES
from components.ui.assembled_mesh_view import CONFIG, MODEL

_REPORT = "OpenSees_Complete_Export_Report_V118.json"
_MANIFEST = "OpenSees_Export_Manifest_V118.json"
_REBUILD_MARKER = "CLEAR_BEAM_REBUILD_STATUS.json"
_METADATA = "OpenSees_Source_Model_Metadata_V118.json"
_RUNTIME_ENTRY = Path("OpenSees_Runtime_V118") / "OpenSees_Complete_Export_V118.py"
_ROLE_SCRIPTS = {
    "gravity_model_script": "OpenSees_Complete_Gravity_Model.py",
    "modal_model_script": "OpenSees_Complete_Linear_Model.py",
    "linear_model_script": "OpenSees_Complete_Linear_Model.py",
    "nonlinear_model_script": "OpenSees_Complete_Nonlinear_Model.py",
}


@dataclass(frozen=True, slots=True)
class StudioCase:
    """Selected source owner and verified native kN-m-s assembly snapshot.

    [REF docs/source/components/ui/opensees_studio_case.py.md]
    The launch flag covers local file binding. Each stage applies its own gates.
    """

    root: Path
    model_path: Path
    config_path: Path
    report_path: Path | None
    model_sha256: str
    config_sha256: str
    payload: dict
    source_edb_sha256: str | None
    can_launch_analyses: bool


def _optional_file(path):
    require_unlinked_export_path(path)
    if path.is_file():
        return path
    if path.exists():
        raise ValueError(f"Expected a saved export file at {path}")
    return None


def _require_file(path):
    if _optional_file(path) is None:
        raise FileNotFoundError(f"Saved assembly file missing at {path}")
    return path


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key {key!r}")
        result[key] = value
    return result


def _read(path):
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_object)
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
    except ValueError as exc:
        raise ValueError(f"Invalid saved export JSON in {path.name}. {exc}") from exc
    return data, sha256(raw).hexdigest()


def _root_for(selected):
    path = require_unlinked_export_path(selected).resolve()
    if path.is_file() and path.name == MODEL:
        path = path.parent
    if not path.is_dir():
        raise NotADirectoryError(path)
    root = export_root_for(path)
    rebuilds = root / canonical_stage_folder("MODEL") / "REBUILDS"
    if path == rebuilds or rebuilds in path.parents:
        variant = next((parent for parent in (path, *path.parents)
                        if (parent / _REBUILD_MARKER).exists()
                        or is_linked_path(parent / _REBUILD_MARKER)), None)
        if variant is None or rebuilds not in variant.parents:
            raise ValueError("Select an explicit completed clear-beam rebuild")
        return variant
    if any((path / name).exists() or is_linked_path(path / name)
           for name in (MODEL, CONFIG, _REPORT, _MANIFEST, _REBUILD_MARKER)):
        return path
    return root


def _tag(value, label):
    if type(value) is int and value > 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]*", value):
        return int(value)
    raise ValueError(f"Invalid {label} node tag {value!r}")


def _number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _vector(value, size, label):
    if not isinstance(value, list) or len(value) != size or not all(map(_number, value)):
        raise ValueError(f"Invalid {label} vector")


def _references(values, nodes, label):
    tags = [_tag(value, label) for value in values]
    if len(set(tags)) != len(tags) or any(tag not in nodes for tag in tags):
        raise ValueError(f"Missing or repeated node in {label} connectivity")
    return tags


def _validate_model(data, report):
    coordinates = data.get("nodes")
    if not isinstance(coordinates, dict) or not coordinates:
        raise ValueError("Saved assembly has no node coordinates")
    nodes = set()
    for key, point in coordinates.items():
        nodes.add(_tag(key, "assembled"))
        _vector(point, 3, f"assembled node {key} coordinates")

    expected_counts = {"mesh_nodes": len(nodes)}
    for plural, label, size, count_name in (
        ("frames", "frame", 2, "frame_segments"),
        ("shells", "shell", 4, "shell_mesh_cells"),
    ):
        elements = data.get(plural)
        if not isinstance(elements, list):
            raise ValueError(f"Saved assembly has no {plural} list")
        for index, element in enumerate(elements, 1):
            if not isinstance(element, dict) or not isinstance(element.get("properties"), dict):
                raise ValueError(f"Missing {label} {index} assignment")
            ends = element.get("nodes")
            if not isinstance(ends, list) or len(ends) != size:
                raise ValueError(f"Invalid {label} {index} connectivity")
            _references(ends, nodes, f"{label} {index}")
        expected_counts[count_name] = len(elements)
    if not data["frames"] and not data["shells"]:
        raise ValueError("Saved assembly has no frames or shell cells")
    for key, count in expected_counts.items():
        if key in report and report[key] != count:
            raise ValueError(f"Saved assembly report {key} count disagrees with the model")

    supports = data.get("supports")
    if not isinstance(supports, dict):
        raise ValueError("Saved assembly has no support assignment map")
    _references(supports, nodes, "support")
    for key, flags in supports.items():
        if (not isinstance(flags, list) or len(flags) != 6
                or any(type(flag) not in (int, bool) or flag not in (0, 1) for flag in flags)):
            raise ValueError(f"Invalid six-DOF support flags at node {key}")

    diaphragms = data.get("diaphragms", [])
    if not isinstance(diaphragms, list):
        raise ValueError("Invalid diaphragm assignments")
    masters = set()
    for group in diaphragms:
        if not isinstance(group, dict) or not isinstance(group.get("slave_node_tags"), list):
            raise ValueError("Invalid diaphragm assignment")
        tag = _tag(group.get("master_tag"), "diaphragm master")
        if tag in nodes or tag in masters:
            raise ValueError(f"Repeated diaphragm master tag {tag}")
        _vector(group.get("master_xyz"), 3, f"diaphragm master {tag} coordinates")
        _references(group["slave_node_tags"], nodes, f"diaphragm {tag}")
        masters.add(tag)

    from components.model.load_and_diaphragm_audit import rigid_floor_check
    rigid_floor_check(data)
    all_nodes = nodes | masters
    for field in ("unfactored_patterns", "gravity"):
        patterns = data.get(field, {})
        if not isinstance(patterns, dict):
            raise ValueError(f"Invalid {field} load map")
        for name, loads in patterns.items():
            if not isinstance(loads, dict):
                raise ValueError(f"Invalid nodal loads in {name}")
            _references(loads, all_nodes, f"{name} load")
            for key, load in loads.items():
                _vector(load, 6, f"{name} nodal load at {key}")
    masses = data.get("nodal_mass", {})
    if not isinstance(masses, dict) or not all(map(_number, masses.values())):
        raise ValueError("Invalid nodal mass map")
    _references(masses, all_nodes, "mass")


def _rebuild_source(root, marker, config):
    if not marker:
        return None
    status, _ = _read(marker)
    original = status.get("original_source_dir")
    destination = status.get("new_export_directory")
    if (status.get("status") != "EXPORT_VERIFIED_NOT_GRAVITY_SOLVED"
            or not isinstance(original, str) or not original
            or not isinstance(destination, str) or Path(destination).resolve() != root
            or config.get("etabs_beam_weight_policy") != "ETABS_BEAM_CLEAR_LENGTH"
            or config.get("etabs_clear_beam_weight_confirmed") is not True):
        raise ValueError("Selected model rebuild is incomplete or unverified")
    require_rebuild_root(original, root)
    source_edb = status.get("source_edb_sha256")
    if source_edb is not None and (not isinstance(source_edb, str)
                                  or re.fullmatch(r"[0-9a-f]{64}", source_edb) is None):
        raise ValueError("Selected model rebuild has an invalid source EDB SHA-256")
    return source_edb


def _analysis_binding(root, manifest):
    if manifest is None:
        return False
    if manifest.get("elastic_assembled") is not True or manifest.get("report") != _REPORT:
        raise ValueError("Saved export manifest does not identify a completed assembly report")
    for key, expected in _ROLE_SCRIPTS.items():
        declared = manifest.get(key)
        if declared is not None and declared != expected:
            raise ValueError(f"Saved export manifest has an invalid local role script for {key}")
    files = (*REQUIRED_SOURCE_FILES, *_ROLE_SCRIPTS.values(), _RUNTIME_ENTRY)
    present = [_optional_file(root / name) for name in files]
    return (all(manifest.get(key) for key in _ROLE_SCRIPTS)
            and all(file is not None and file.stat().st_size for file in present))


def load_case(selected: str | Path, *, expected_edb=None, expected=None, expected_cap=None) -> StudioCase:
    """Read the selected local assembly and verify its input bindings.

    [REF docs/source/components/ui/opensees_studio_case.py.md]
    """
    root = _root_for(selected)
    if has_incomplete_import(root):
        raise ValueError("Selected ETABS import is incomplete")
    config_path = _require_file(root / CONFIG)
    model_path = _require_file(root / MODEL)
    report_path = _optional_file(root / _REPORT)
    manifest_path = _optional_file(root / _MANIFEST)
    marker = _optional_file(root / _REBUILD_MARKER)
    receipt_path = _optional_file(root / IMPORT_COMPLETION)
    if report_path is None and any((manifest_path, marker, receipt_path)):
        raise ValueError("Selected assembly report is missing")

    payload, model_sha = _read(model_path)
    config, config_sha = _read(config_path)
    if payload.get("config_sha256") != config_sha:
        raise ValueError("Saved config SHA-256 differs from the assembled model. Rebuild the saved export.")
    if config.get("outrigger_layout"):
        from components.model.outrigger_layout import RECEIPT

        receipt, _ = _read(_require_file(root / RECEIPT))
        if (receipt.get("model_sha256") != model_sha
                or any(receipt.get(key) != value for key, value in config["outrigger_layout"].items())):
            raise ValueError("The saved truss variant receipt does not match its assembled model.")
    for data in (payload, config):
        if data.get("units", "kN-m-s") != "kN-m-s":
            raise ValueError("Saved assembly units must be kN-m-s")
    metadata_path = _optional_file(root / _METADATA)
    if metadata_path:
        metadata, _ = _read(metadata_path)
        if metadata.get("present_units") not in (None, 6):
            raise ValueError("Saved ETABS metadata units disagree with the kN-m-s assembly")

    report = {}
    source_edb = _rebuild_source(root, marker, config)
    if report_path is not None:
        report, report_sha = _read(report_path)
        if report.get("elastic_assembled") is not True or report.get("assembly_errors") != []:
            raise ValueError("Selected assembly report does not record a successful elastic assembly")
        receipt = verify_import_completion(root, report_name=_REPORT, report_sha256=report_sha)
        if receipt:
            if source_edb is not None and source_edb != receipt["source_edb_sha256"]:
                raise ValueError("Selected assembly receipt and rebuild source EDB SHA-256 disagree")
            source_edb = receipt["source_edb_sha256"]

    if expected_edb is not None:
        from components.shared.file_hashing import sha256_file
        if source_edb is None or sha256_file(expected_edb) != source_edb:
            raise ValueError("The selected ETABS EDB SHA-256 does not match this export. "
                             "Select its matching export or import the selected EDB.")
    if ("model_geometry_sha256" in report or "input_identity" in report
            or expected is not None or expected_cap is not None):
        from components.model.input_identity import verify_assembly_identity
        verify_assembly_identity(payload, report, expected=expected, expected_cap=expected_cap)
    _validate_model(payload, report)
    manifest = _read(manifest_path)[0] if manifest_path else None
    can_launch = _analysis_binding(root, manifest) and saved_project_v156_root(root) is None
    if has_incomplete_import(root):
        raise ValueError("Selected ETABS import became incomplete during the read")
    return StudioCase(root, model_path, config_path, report_path, model_sha, config_sha,
                      payload, source_edb, can_launch)
