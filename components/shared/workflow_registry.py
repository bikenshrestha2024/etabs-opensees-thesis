"""Stable workflow navigation, separate from physical analysis-stage identifiers.

This registry describes current numbered paths and historical compatibility names.
Navigation numbers do not assert numerical prerequisites or acceptance.
"""
from __future__ import annotations

from dataclasses import dataclass

# The startup archive predates the frozen 56-path numbering inventory.
_PRE_NUMBERING_STARTUP_ALIASES = ("01_START_ETABS_TO_OPENSEES.py", "RUN_ETABS_TO_OPENSEES.py")


@dataclass(frozen=True)
class Operation:
    """Immutable navigation record, not an engineering result.

    [REF docs/source/components/shared/workflow_registry.py.md] Navigation contract.
    """
    module_id: str
    display_number: int
    launcher: str
    historical_launcher: str | None
    phase: str
    legacy_indexed: bool
    aliases: tuple[str, ...] = ()

    @property
    def proposed_launcher(self) -> str:
        return self.launcher

    @property
    def compatibility_aliases(self) -> tuple[str, ...]:
        """Return supported aliases across both startup and numbering migrations."""
        if self.module_id == "main_gui":
            return (*self.aliases, *_PRE_NUMBERING_STARTUP_ALIASES)
        return self.aliases


# Each row is (stable ID, historical path, phase, listed in old canonical index,
# forwarding paths). Display numbering is derived, never used as a model key.
_NUMBERING_BASELINE = (
    ("main_gui", "01_MAIN_GUI.py", "A", True, ("01.py", "01_WORKFLOW_START.py")),
    ("input_readiness", "02_INPUT_READINESS.py", "A", True, ("02_MODEL_INPUTS_AND_READINESS.py",)),
    ("organize_etabs_export", "09_ORGANIZE_ETABS_EXPORT.py", "A", False, ()),
    ("audit_export_folders", "22_AUDIT_EXPORT_FOLDERS.py", "A", False, ()),
    ("nbc105_input_sync", "22_NBC105_INPUT_SYNC.py", "A", True, ()),
    ("material_parameter_setup", "03_MATERIAL_PARAMETER_SETUP.py", "B", True, ("14_MATERIAL_PARAMETER_SETUP.py",)),
    ("literature_material_profiles", "04_LITERATURE_MATERIAL_PROFILES.py", "B", True, ("15_LITERATURE_MATERIAL_PROFILES.py",)),
    ("steel02_calibration", "05_STEEL02_CALIBRATION.py", "B", True, ("13_STEEL02_CALIBRATION.py",)),
    ("calibrate_fvd_from_test", "30_CALIBRATE_FVD_FROM_TEST.py", "B", True, ()),
    ("material_device_validation", "06_MATERIAL_DEVICE_VALIDATION.py", "B", True, ("11_MATERIAL_DEVICE_VALIDATION.py",)),
    ("native_device_benchmark", "29_NATIVE_DEVICE_BENCHMARK.py", "B", True, ()),
    ("wall_validation", "07_WALL_VALIDATION.py", "B", True, ("10_WALL_VALIDATION.py",)),
    ("export_material_section_library", "08_EXPORT_MATERIAL_SECTION_LIBRARY.py", "B", False, ()),
    ("component_results", "08_COMPONENT_RESULTS.py", "B", True, ("16_COMPONENT_RESULTS.py",)),
    ("literature_component_demo", "09_LITERATURE_COMPONENT_DEMO.py", "B", True, ("17_LITERATURE_COMPONENT_DEMO.py",)),
    ("audit_load_connections", "19_AUDIT_LOAD_CONNECTIONS.py", "C", True, ("20_AUDIT_LOAD_CONNECTIONS.py",)),
    ("gravity", "10_GRAVITY.py", "C", True, ("03_GRAVITY.py",)),
    ("modal_uls_sls", "11_MODAL_ULS_SLS.py", "D", True, ("04_MODAL_ULS_SLS.py",)),
    ("nbc105_rc_dual_c_d_targets", "34_NBC105_RC_DUAL_C_D_TARGETS.py", "D", True, ()),
    ("nbc105_pair_spectrum_audit", "32_NBC105_PAIR_SPECTRUM_AUDIT.py", "D", True, ()),
    ("nbc105_vertical_applicability_review", "33_NBC105_VERTICAL_APPLICABILITY_REVIEW.py", "D", True, ()),
    ("equivalent_static", "12_EQUIVALENT_STATIC.py", "D", True, ("05_EQUIVALENT_STATIC.py",)),
    ("response_spectrum", "13_RESPONSE_SPECTRUM.py", "D", True, ("06_RESPONSE_SPECTRUM.py",)),
    ("linear_time_history", "14_LINEAR_TIME_HISTORY.py", "D", True, ("07_LINEAR_TIME_HISTORY.py",)),
    ("trace_failed_element", "20_TRACE_FAILED_ELEMENT.py", "E", True, ("21_TRACE_FAILED_ELEMENT.py",)),
    ("nltha_triage", "21_NLTHA_TRIAGE.py", "E", True, ()),
    ("building_nonlinear_trial", "15_BUILDING_NONLINEAR_TRIAL.py", "E", True,
     ("08_BUILDING_NONLINEAR_TRIAL.py", "17_BUILDING_FULL_NONLINEAR.py", "18_BUILDING_FULL_NONLINEAR.py")),
    ("nonlinear_reviewed_model", "16_NONLINEAR_REVIEWED_MODEL.py", "E", True, ("09_NONLINEAR_REVIEWED_MODEL.py",)),
    ("soil_c_nltha_preflight", "35_SOIL_C_NLTHA_PREFLIGHT.py", "E", True, ()),
    ("soil_c_nltha_run_matrix", "36_SOIL_C_NLTHA_RUN_MATRIX.py", "F", True, ()),
    ("direct_existing_nltha", "38_DIRECT_EXISTING_NLTHA.py", "F", True, ()),
    ("nonlinear_performance", "18_NONLINEAR_PERFORMANCE.py", "G", True, ("12_NONLINEAR_PERFORMANCE.py",)),
    ("outrigger_comparison", "27_COMPARE_OUTRIGGERS.py", "G", True, ()),
    ("thesis_evidence_dashboard", "37_THESIS_EVIDENCE_DASHBOARD.py", "G", True, ()),
)

_ADDED_LAUNCHERS = (
    ("verification_studio", "VERIFICATION_STUDIO", "H"),
    ("ground_motion_provenance", "GROUND_MOTION_PROVENANCE", "H"),
    ("opensees_studio", "OPENSEES_STUDIO", "I"),
    ("stiffness_conditioning", "STIFFNESS_CONDITIONING", "H"),
    ("nodal_transfer", "NODAL_TRANSFER", "H"),
    ("stiffness_sensitivity", "STIFFNESS_SENSITIVITY", "H"),
    ("storey_stiffness", "STOREY_STIFFNESS", "H"),
    ("stiffness_change", "STIFFNESS_CHANGE", "H"),
    ("fvd_layout_study", "FVD_LAYOUT_STUDY", "H"),
    ("coupled_wall_check", "COUPLED_WALL_CHECK", "H"),
    ("my_own_checks", "MY_OWN_CHECKS", "H"),
    ("main_nltha_run", "MAIN_NLTHA_RUN", "F"),
    ("nbc_calculation_book", "NBC_CALCULATION_BOOK", "F"),
)


def _migrated_operation(number, module_id, historical_launcher, phase, indexed, aliases):
    launcher = f"{number:02d}_{historical_launcher[3:]}"
    if launcher != historical_launcher:
        aliases = (*aliases, historical_launcher)
    return Operation(module_id, number, launcher, historical_launcher, phase, indexed,
                     tuple(dict.fromkeys(aliases)))


OPERATIONS = (
    *(_migrated_operation(number, *row) for number, row in enumerate(_NUMBERING_BASELINE, 1)),
    *(Operation(module_id, number, f"{number:02d}_{stem}.py", None, phase, False)
      for number, (module_id, stem, phase) in enumerate(_ADDED_LAUNCHERS, len(_NUMBERING_BASELINE) + 1)),
)
CANONICAL = {op.display_number: op.launcher for op in OPERATIONS}

_NUMBERED_TOOL_FILES = {
    "verification_studio": (
        "tools/verification_studio/ETABS_OpenSees_Verification_Studio_ALL_IN_ONE.py",
        "tools/verification_studio/expanded_benchmarks.py",
    ),
    "ground_motion_provenance": (
        "tools/verify_original_matched_pairs.py",
        "tools/verify_matched_waveforms.py",
        "docs/ground_motions/seismomatch_20261104/matched_component_register.csv",
        "docs/ground_motions/seismomatch_20261104/original_component_register.csv",
    ),
}

# Stage 17 is historically indexed but forwards to the exploratory GUI; it
# is not a second independent nonlinear implementation. Preserve the old
# index as historical data only.
LEGACY_CANONICAL = {int(op.historical_launcher[:2]): op.historical_launcher for op in OPERATIONS
                    if op.legacy_indexed and op.historical_launcher is not None}
LEGACY_CANONICAL[17] = "17_BUILDING_FULL_NONLINEAR.py"
LEGACY_CANONICAL = dict(sorted(LEGACY_CANONICAL.items()))

_BY_KEY = {}
for _op in OPERATIONS:
    for _key in (_op.module_id, _op.launcher, *_op.compatibility_aliases):
        if _key in _BY_KEY:
            raise ValueError(f"Duplicate workflow registry key: {_key}")
        _BY_KEY[_key] = _op


def resolve_launcher(key: str) -> str:
    """Resolve a stable ID or exact historical filename to its current owner.

    Do not accept bare numbers: they are ambiguous in the legacy namespace.
    This is a navigation lookup, not a command executor.

    [REF docs/source/components/shared/workflow_registry.py.md] Alias resolution.
    """
    return _BY_KEY[key].launcher


def proposed_migration() -> dict[str, str]:
    """Return the collision-checked historical-to-proposed filename map.

    [REF docs/source/components/shared/workflow_registry.py.md] Migration preflight.
    The map translates baseline paths to current executable destinations.
    """
    targets = [op.proposed_launcher.casefold() for op in OPERATIONS]
    if len(set(targets)) != len(targets):
        raise ValueError("Proposed launcher collision")
    mapping = {name: op.launcher for op in OPERATIONS if op.historical_launcher is not None
               for name in (op.historical_launcher, *op.aliases)}
    owners = {name.casefold(): target.casefold() for name, target in mapping.items()}
    if len(owners) != len(mapping):
        raise ValueError("Historical launcher case collision")
    if any(target in owners and owners[target] != target for target in targets):
        raise ValueError("Proposed path would overwrite a different operation")
    return mapping


def numbered_input_command(module_id, export_dir, *, state=None, measured_csv=None, output=None):
    """Return canonical CLI argv after the interpreter, without execution.
    [REF docs/source/components/shared/workflow_registry.py.md]
    """
    if module_id in ("organize_etabs_export", "audit_export_folders"):
        if any(v is not None for v in (state, measured_csv, output)):
            raise ValueError("Unexpected export-audit options")
        return (resolve_launcher(module_id), str(export_dir))
    if module_id == "nbc105_input_sync":
        if state not in ("ULS", "SLS") or measured_csv is not None or output is not None:
            raise ValueError("Explicit ULS/SLS state required")
        return (resolve_launcher(module_id), "--export", str(export_dir), "--state", state)
    if module_id == "calibrate_fvd_from_test":
        if state is not None or not measured_csv or not output:
            raise ValueError("Explicit measured CSV and fresh output required")
        return (resolve_launcher(module_id), str(measured_csv), "--output", str(output))
    raise ValueError("Not a numbered input CLI: " + str(module_id))


def numbered_tool_files(module_id):
    """Return supporting files needed by a numbered launcher.

    [REF docs/source/components/shared/workflow_registry.py.md]
    """
    return _NUMBERED_TOOL_FILES.get(module_id, ())


def package_numbered_tools(source, runtime):
    """Copy the standalone tools and public registers into a generated runtime.

    [REF docs/source/components/shared/workflow_registry.py.md]
    """
    from pathlib import Path
    from shutil import copy2
    from components.inputs.export_mirror import require_unlinked_export_path

    source, runtime = Path(source).resolve(), Path(runtime).resolve()
    if source == runtime:
        return
    for files in _NUMBERED_TOOL_FILES.values():
        for relative in files:
            original = source / relative
            if original.is_file():
                target = require_unlinked_export_path(runtime / relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                require_unlinked_export_path(target)
                copy2(original, target)
