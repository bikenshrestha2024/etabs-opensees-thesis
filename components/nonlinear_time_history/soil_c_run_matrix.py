"""Generate (never execute) 112 independent Soil C model/event/state run configs.

7 variants M0–M6 x 8 matched pairs x 2 limit states = 112 configurations.
Each contains BOTH simultaneous orientations XY and YX in a fresh domain,
for 224 intended nonlinear analyses; no solver is launched.

Mandatory source: docs/ground_motions/seismomatch_20261104/
The source files are private and must NOT be copied into GitHub.
[REF none: run-configuration generator; the NBC105-2025 pairing checks are in soil_c_nltha_suite]
"""
from __future__ import annotations
from components.nbc105.constants import GRAVITY_M_S2
import argparse
import json
from pathlib import Path

from components.nonlinear_time_history.soil_c_nltha_suite import (
    EVENT_ORDER, FIELD_TYPE, REGISTER, register_rows,
)

from components.inputs.output_contract import atomic_json, refuse_source_overwrite, write_table
from components.shared.file_hashing import sha256_file

from components.nonlinear_time_history.variant_comparison import VARIANTS as VARIANT_DESCRIPTIONS

VARIANTS = tuple(VARIANT_DESCRIPTIONS)
STATES=("ULS","SLS")


def resolve_sources(folder, *, register=None):
    """Locate 16 registered sources by SHA; independent of browser suffixes. [REF AGENTS.md "Soil C primary NLTHA data invariants"]"""
    src=Path(folder).expanduser().resolve()
    if not src.is_dir():
        raise NotADirectoryError(src)
    rows=register_rows(register) if register else register_rows()
    # Only expected text exports; never scan/commit proprietary building files.
    expected={row["matched_sha256"].lower() for row in rows.values()}
    if len(expected) != len(rows):
        raise ValueError("Registered waveform SHA256 values must be distinct")
    discovered={}
    for path in src.rglob("*.txt"):
        digest=sha256_file(path)
        if digest not in expected:
            continue
        if digest in discovered:
            raise ValueError("Duplicate source bytes / ambiguous waveform matching: "+digest)
        discovered[digest]=str(path.resolve())
    missing=[]
    mapped={}
    for event in EVENT_ORDER:
        for comp in ("A","B"):
            digest=rows[event,comp]["matched_sha256"].lower()
            if digest not in discovered:
                missing.append(event+" "+comp)
            else:
                mapped[event,comp]=discovered[digest]
    if missing:
        raise ValueError("Missing original registered Soil C matched exports: "+", ".join(missing))
    return mapped


def _unique_model_keys(pairs):
    """Reject ambiguous model assignments before any file is written.

    [REF docs/source/components/nonlinear_time_history/soil_c_run_matrix.py.md]
    """
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate model JSON key: " + repr(key))
        result[key] = value
    return result


def _verify_explicit_sources(sources):
    """Verify each explicit A/B path against the canonical source register.

    This is byte identity, not spectral matching or engineering approval.
    [REF AGENTS.md "Soil C primary NLTHA data invariants"]
    """
    rows = register_rows()
    expected = {key: rows[key]["matched_sha256"].lower() for key in sources}
    if len(set(expected.values())) != len(expected):
        raise ValueError("Registered waveform SHA256 values must be distinct")
    for key, raw in sources.items():
        path = Path(raw)
        if not path.is_file():
            raise FileNotFoundError(f"Missing registered waveform for {key}: {path}")
        if sha256_file(path) != expected[key]:
            raise ValueError(f"Registered waveform SHA256 mismatch for {key}: {path}")


def create_configs(*,models_json,matched_dir,output_dir,dt_s=.005,
                   allow_existing=False,source_map=None):
    """Generate 112 configuration files; do not launch or approve analyses.

    Parameters are model-map JSON, matched-record directory, derived output
    directory, proposed integration step in seconds, overwrite opt-in, and
    an optional explicit map of registered (event, component) source paths.
    Both discovery routes require exact source bytes. No modal, material,
    scaling-log or structural acceptance is inferred.

    [REF AGENTS.md "Soil C primary NLTHA data invariants"]
    """
    if isinstance(dt_s, bool):
        raise ValueError("Analysis timestep must be numeric seconds, not boolean")
    dt=float(dt_s)
    if not 0<dt<=.005:
        raise ValueError("Use a positive preliminary dt<=0.005s; current modal bound may require less")
    model_path = Path(models_json).expanduser().resolve()
    model_map=json.loads(model_path.read_text(encoding="utf-8-sig"),
                         object_pairs_hook=_unique_model_keys)
    if not isinstance(model_map,dict) or set(model_map)!=set(VARIANTS):
        raise ValueError("models JSON requires exact M0..M6 keys")
    models={}
    for key,val in model_map.items():
        if not isinstance(val, str) or not val.strip():
            raise ValueError("Invalid model export directory for " + key)
        path=Path(val).expanduser().resolve()
        if not path.is_dir():
            raise NotADirectoryError("No model export folder for "+key+": "+str(path))
        models[key]=str(path)
    # These labels represent seven independent model variants. Reusing a
    # canonical export directory under different labels would produce a
    # valid-looking run matrix whose building physics is duplicated.
    # Keep this before even resolving waveform inputs or creating outputs.
    seen_dirs={}
    for variant,folder in models.items():
        if folder in seen_dirs:
            raise ValueError(
                "M0–M6 require distinct model export directories: "
                +seen_dirs[folder]+" and "+variant+" both resolve to "+folder)
        seen_dirs[folder]=variant
    # An explicitly supplied source map is authoritative. An empty mapping
    # must fail closed instead of silently scanning the private matched-data
    # directory, which can select unrelated files from a different run.
    if source_map is None:
        sources=resolve_sources(matched_dir)
    else:
        if not source_map:
            raise ValueError("source_map must contain the 16 explicit event/component mappings")
        sources=source_map
    # Every source component must have a unique explicit identity. When a
    # caller supplies a map, never silently ignore extra keys or alias the
    # same waveform under different registered earthquake/component labels.
    required={(event,comp) for event in EVENT_ORDER for comp in ("A","B")}
    if not isinstance(sources,dict) or set(sources)!=required:
        raise ValueError("Expected exactly 16 registered event/component waveform mappings")
    normalized={}
    seen_waveforms={}
    for key in sorted(required):
        raw=sources[key]
        if not isinstance(raw,(str,Path)) or not str(raw).strip():
            raise ValueError("Invalid waveform path for "+str(key))
        full=str(Path(raw).expanduser().resolve())
        if full in seen_waveforms:
            raise ValueError(
                "Expected distinct waveform source paths: "
                +str(seen_waveforms[full])+" and "+str(key)
                +" resolve to "+full)
        seen_waveforms[full]=key
        normalized[key]=full
    sources=normalized
    if source_map is not None:
        _verify_explicit_sources(sources)
    root=Path(output_dir).expanduser().absolute()
    if any(part.is_symlink() for part in (root, *root.parents)):
        raise ValueError("Refusing linked run-matrix output: " + str(root))
    root = root.resolve()
    configurations=[]
    for variant in VARIANTS:
        for state in STATES:
            for event in EVENT_ORDER:
                case_root=root/"results"/variant/state/event.replace(" ","_")
                config_path=root/"configs"/variant/state/(event.replace(" ","_")+".json")
                cfg={
                    "analysis_intent":"RESEARCH_DIAGNOSTIC",
                    "model_folder":models[variant],
                    "output_dir":str(case_root),
                    "soil_type":"C",
                    "soil_c_primary_nltha":True,
                    "earthquake_event":event,
                    # Output provenance: without these exact identifiers the
                    # existing runner emits UNASSIGNED / UNSPECIFIED.
                    "variant_id":variant,
                    "variant_description":VARIANT_DESCRIPTIONS[variant],
                    "pair_id":event,
                    "source_records_already_scaled":True,
                    "x_path":str(sources[event,"A"]),
                    "y_path":str(sources[event,"B"]),
                    "scale":1.0,
                    "limit_state":state,
                    "orientations":["XY","YX"],
                    "diagnostic_excitation":"XY",
                    "dt_s":dt,
                    "nonlinear_walls":True,
                    "duration_s":None,
                    "nbc105_2025_design_evidence":None,
                    # Deliberately omitted until the documented source
                    # modal output and actual scale logs are examined.
                    # No placeholder mode IDs may be promoted as thesis evidence.
                    "damping_reference_modes":None,
                    "seismomatch_original_pair_scale_evidence":None,
                    "rayleigh_device_exclusion_reviewed":False,
                    "sls_seismic_input_basis_reviewed":False,
                    "target_workbook_sha256":
                        "fe513b2dc8ad33dda870a2eeefba07f3c6ae8dc8ff92f332b20a323a9d9c63a8",
                    "target_spectrum_kind":"SOIL_C_ULS_C_OVER_OMEGA_U",
                    "input_record_class":"MATCHED_SEISMOMATCH_SOIL_C",
                    "gorkha_processing_reviewed":False,
                    "loma_end_policy":"reject",
                    "engineering_reviewer":None,
                    "source_evidence_not_yet_complete":True,
                }
                configurations.append((config_path,cfg,variant,state,event))
    manifest=root/"00_SOIL_C_M0_M6_RUN_MATRIX.csv"
    summary_path=root/"00_SOIL_C_RESEARCH_RUN_MATRIX.json"
    destinations = [p for p, *_ in configurations] + [manifest, summary_path]
    required_directories = {parent for path in destinations for parent in path.parents}
    protected = [model_path, REGISTER, *map(Path, sources.values())]
    # Check all output destinations before publication, including aliases to
    # the model map or registered waveform bytes. The overwrite opt-in is
    # for derived outputs only, never source evidence.
    seen_outputs = {}
    for path in destinations:
        resolved = path.resolve()
        if any(resolved.is_relative_to(Path(folder)) for folder in models.values()):
            raise ValueError("Refusing to write run matrix inside a model export: " + str(path))
        if any(part.is_symlink() for part in (path, *path.parents)):
            raise ValueError("Refusing linked run-matrix output: " + str(path))
        if path.exists():
            refuse_source_overwrite(path, protected)
            if not allow_existing:
                raise FileExistsError("Refusing to overwrite existing analysis configs: " + str(path))
            if not path.is_file():
                raise ValueError("Run-matrix output must be a regular file: " + str(path))
            identity = path.stat()
            if identity.st_ino:
                key = (identity.st_dev, identity.st_ino)
                if key in seen_outputs:
                    raise ValueError("Aliased run-matrix outputs: " + str(seen_outputs[key]) + " and " + str(path))
                seen_outputs[key] = path
    # A planned solver output may not point into a model export either.
    seen_result_dirs = set()
    for _, cfg, *_ in configurations:
        planned = Path(cfg["output_dir"])
        required_directories.update(planned.parents)
        if any(part.is_symlink() for part in (planned, *planned.parents)):
            raise ValueError("Refusing linked run result directory: " + str(planned))
        result_dir = planned.resolve()
        if result_dir in seen_result_dirs:
            raise ValueError("Aliased run result directories: " + str(result_dir))
        seen_result_dirs.add(result_dir)
        if planned.exists() and not planned.is_dir():
            raise ValueError("Run result destination is not a directory: " + str(planned))
        if planned.is_dir() and any(planned.iterdir()):
            raise FileExistsError("Refusing to associate new run matrix with existing result evidence: " + str(planned))
        if any(result_dir.is_relative_to(Path(folder)) or Path(folder).is_relative_to(result_dir)
               for folder in models.values()):
            raise ValueError("Run result directory overlaps a model export: " + str(result_dir))
    for directory in sorted(required_directories):
        if directory.exists() and not directory.is_dir():
            raise NotADirectoryError("Run-matrix destination requires a directory: " + str(directory))
    root.mkdir(parents=True,exist_ok=True)
    for path,cfg,*_ in configurations:
        refuse_source_overwrite(path, protected)
        atomic_json(path, cfg)
    columns = ("order","variant","limit_state","earthquake","orientations",
               "expected_analysis_count","study_field_group","config_file",
               "output_directory","status","blocking_review","variant_description")
    rows = []
    for i,(path,cfg,variant,state,event) in enumerate(configurations,1):
        blocking=("GORKHA_ORIGINAL_120S_VS_MATCHED_322_94S" if event=="Gorkha"
                  else "LOMA_ONE_SAMPLE_DIFFERENCE" if event=="Loma Prieta" else
                    "MATERIAL_AND_MODAL_VERIFICATION_NOT_COMPLETE")
        rows.append(dict(zip(columns, (i,variant,state,event,"XY + YX",2,FIELD_TYPE[event],
                             str(path),cfg["output_dir"],"NOT_EXECUTED",blocking,
                             VARIANT_DESCRIPTIONS[variant]))))
    refuse_source_overwrite(manifest, protected)
    write_table(manifest, rows, columns=columns)
    summary={
        "status":"CONFIGURATION_ONLY_NOT_EXECUTED",
        "soil_type":"C", "models":list(VARIANTS), "states":list(STATES),
        "variant_descriptions":dict(VARIANT_DESCRIPTIONS),
        "earthquakes":list(EVENT_ORDER), "configs_generated":len(configurations),
        "orientations_per_config":["XY","YX"],"intended_total_analyses":len(configurations)*2,
        "matched_input_additional_scale":1.,
        "path_factor_for_g_input_m_s2":GRAVITY_M_S2,
        "record_original_scale_factor_logs_verified":False,
        "target_workbook_sha256":"fe513b2dc8ad33dda870a2eeefba07f3c6ae8dc8ff92f332b20a323a9d9c63a8",
        "target":"NBC_105_2025_SOIL_C_ULS_RC_DUAL",
        "sls_seismic_input_review_required":True,
        "damping_mode_selection_required":True,
        "all_materials_and_wall_geometry_approved":False,
        "gorkha_processing_approved":False,"loma_endpoint_policy_approved":False,
        "review_before_execution":True,
        "manifest":str(manifest),
    }
    refuse_source_overwrite(summary_path, protected)
    atomic_json(summary_path, summary)
    return summary


def main():
    """Parse CLI arguments and print the Soil C run-matrix configs as JSON. [REF docs/source/components/nonlinear_time_history/soil_c_run_matrix.py.md (software rule; no external source)]"""
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--models-json",required=True)
    p.add_argument("--matched-dir",required=True)
    p.add_argument("--output-dir",required=True)
    p.add_argument("--dt",type=float,default=.005)
    a=p.parse_args()
    print(json.dumps(create_configs(models_json=a.models_json,
           matched_dir=a.matched_dir,output_dir=a.output_dir,dt_s=a.dt),indent=2))

if __name__=="__main__":
    main()
