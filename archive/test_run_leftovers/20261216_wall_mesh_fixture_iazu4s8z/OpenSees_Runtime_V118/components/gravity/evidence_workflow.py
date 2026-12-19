"""Centralized review-evidence paths for the gravity GUI.

This module packages already-generated evidence only. It does not run ETABS
or OpenSees and does not infer model equivalence from force equilibrium.
[REF docs/source/components/gravity/comparison_bundle.py.md]
"""
from __future__ import annotations
from pathlib import Path
from components.gravity.comparison_bundle import export_bundle
from components.shared.timing import operation_timing


def _require_same_model_run(result_file, model_script, *, scenario=None):
    """[REF docs/source/components/gravity/evidence_workflow.py.md]
    Verify solved result's source model and support strategy before packaging.

    A valid JSON path or a matching reaction total is not model provenance.
    """
    import json
    result_file=Path(result_file).expanduser().resolve()
    model=Path(model_script).expanduser().resolve()
    payload=json.loads(result_file.read_text(encoding="utf-8-sig"))
    if payload.get("ok") is not True:
        raise ValueError("Selected gravity result has no successful solver status")
    source=payload.get("model_script")
    if not source or Path(source).expanduser().resolve()!=model:
        raise ValueError("Gravity result belongs to a different or unknown source model")
    if scenario is not None and payload.get("wall_support_strategy")!=scenario:
        raise ValueError("Gravity result support strategy does not match selected case")
    return payload


def latest_dual_run(gravity_root, *, model_script=None):
    """Find the most recent two-case result without substituting absent data.

    [REF components/gravity/support_scenarios.py]
    """
    from components.gravity.output_ownership import dual_runs_parent
    base=dual_runs_parent(gravity_root)
    if not base.is_dir():
        base=Path(gravity_root)/"Gravity_Wall_Base_Comparison"
    if not base.is_dir():
        return None
    matches=sorted((p for p in base.iterdir()
        if p.is_dir()
        and (p/"ETABS_SOURCE_SUPPORTS"/"Gravity_Result_V110.json").is_file()
        and (p/"CONTINUOUS_WALL_BASE_FIXED"/"Gravity_Result_V110.json").is_file()),
        reverse=True)
    if model_script is not None:
        # Every dual-run member must belong to this exact model and strategy.
        validated=[]
        for run in matches:
            try:
                _require_same_model_run(
                    run/"ETABS_SOURCE_SUPPORTS"/"Gravity_Result_V110.json",
                    model_script,scenario="ETABS_SOURCE_SUPPORTS")
                _require_same_model_run(
                    run/"CONTINUOUS_WALL_BASE_FIXED"/"Gravity_Result_V110.json",
                    model_script,scenario="CONTINUOUS_WALL_BASE_FIXED")
                validated.append(run)
            except (OSError,ValueError,TypeError,KeyError):
                continue
        matches=validated
    return matches[0] if matches else None


def latest_single_run(gravity_root, *, model_script=None):
    """Find a completed result, including timestamped 32-node diagnostic runs.

    This is file discovery only, not ETABS or source-load validation.
    [REF docs/source/components/gravity/evidence_workflow.py.md]
    """
    import json
    root=Path(gravity_root).expanduser().resolve()
    from components.gravity.output_ownership import section
    diagnostic=root/"Gravity_Reaction_Diagnostic"
    directories=[root]
    if diagnostic.is_dir():
        directories.extend(p for p in diagnostic.iterdir() if p.is_dir())
    # New canonical case paths have support strategy/profile/run identity.
    cases=section(root,"SOLVER")
    if cases.is_dir():
        for mode in ("ETABS_NONZERO_REACTION_DIAGNOSTIC",
                     "ETABS_SOURCE_SUPPORTS","CONTINUOUS_WALL_BASE_FIXED"):
            by_mode=cases/mode
            if by_mode.is_dir():
                directories.extend(p for profile in by_mode.iterdir()
                                   if profile.is_dir() for p in profile.iterdir()
                                   if p.is_dir())
    dual=latest_dual_run(root)
    if dual is not None:
        directories.append(dual/"ETABS_SOURCE_SUPPORTS")
    eligible=[]
    for directory in directories:
        path=directory/"Gravity_Result_V110.json"
        if not path.is_file():
            continue
        try:
            payload=json.loads(path.read_text(encoding="utf-8-sig"))
            if payload.get("ok") is not True:
                continue
            source=payload.get("model_script")
            if model_script is not None:
                if not source or Path(source).expanduser().resolve()!=Path(model_script).expanduser().resolve():
                    continue
            # Copies and fast writes can share a filesystem timestamp. In
            # that case, keep the result with an explicit canonical case path.
            eligible.append((path.stat().st_mtime_ns,directory.is_relative_to(cases),
                             str(path),directory))
        except (OSError,ValueError,TypeError):
            continue
    return max(eligible)[3] if eligible else None


def package_gravity_review(model_script, gravity_root, *,
                           single_run=None, dual_run=None, etabs_json=None,
                           max_file_mb=40):
    """Publish or reuse a versioned ZIP under one central upload folder.

    [REF components/gravity/comparison_bundle.py export_bundle]
    """
    model=Path(model_script).expanduser().resolve()
    root=Path(gravity_root).expanduser().resolve()
    if not model.is_file():
        raise FileNotFoundError("Generated gravity model script missing: "+str(model))
    dual=Path(dual_run).resolve() if dual_run is not None else latest_dual_run(
        root,model_script=model)
    gravity=(Path(single_run).resolve() if single_run is not None else
             latest_single_run(root,model_script=model))
    if gravity is None:
        raise FileNotFoundError(
            "No completed gravity result found in output root, timestamped "
            "Gravity_Reaction_Diagnostic, or dual wall-base runs under "+str(root))
    result=gravity/"Gravity_Result_V110.json"
    if not result.is_file():
        raise FileNotFoundError("Required OpenSees gravity result missing: "+str(result))
    _require_same_model_run(result,model)
    if dual is not None:
        _require_same_model_run(dual/"ETABS_SOURCE_SUPPORTS"/"Gravity_Result_V110.json",
                                model,scenario="ETABS_SOURCE_SUPPORTS")
        _require_same_model_run(dual/"CONTINUOUS_WALL_BASE_FIXED"/"Gravity_Result_V110.json",
                                model,scenario="CONTINUOUS_WALL_BASE_FIXED")
    from components.gravity.output_ownership import uploads_parent, index_path, section
    uploads=uploads_parent(root,create=True)
    if uploads.is_symlink():
        raise ValueError('Refusing linked gravity ZIP directory')
    uploads.mkdir(exist_ok=True)
    output=section(root,'REVIEWS',create=True)/'Gravity_Evidence'
    if output.is_symlink():
        raise ValueError('Refusing linked gravity evidence directory')
    source_etabs=None
    if etabs_json:
        path=Path(etabs_json).expanduser().resolve()
        if path.is_file():
            source_etabs=path
    with operation_timing(root, "Gravity evidence ZIP"):
        report,zip_path=export_bundle(
            model.parent,gravity,output,
            etabs_json=source_etabs,
            dual_run_dir=dual,
            comparison_root=root,
            max_file_mb=max_file_mb,
            zip_output_dir=uploads)
    folder=Path(report["output_folder"])
    paths={
        "latest_upload_pointer":str(index_path(root,"LATEST_GRAVITY_UPLOAD.txt",create=True)),
        "source_export":str(model.parent),
        "gravity_root":str(root),
        "selected_gravity_run":str(gravity),
        "selected_dual_run":str(dual) if dual else None,
        "upload_folder":str(uploads),
        "upload_zip":str(zip_path),
        "extracted_evidence_folder":str(folder),
        "evidence_manifest":str(folder/"EVIDENCE_MANIFEST.json"),
        "exact_file_paths":str(folder/"EVIDENCE_FILE_PATHS.txt"),
        "gui_action_log":str(section(root,"LOGS")/"Gravity_GUI_Actions.log"),
        "missing_file_count":len(report["missing"]),
        "oversized_file_count":len(report["oversize_skipped"]),
        "engineering_acceptance":"NOT_ESTABLISHED_BY_PACKAGING"
    }
    pointer=index_path(root,"LATEST_GRAVITY_UPLOAD.txt",create=True)
    lines=["LATEST GRAVITY REVIEW PACKAGE",
           "This file references outputs on your own computer.",
           "Packaging is NOT a structural validation or ETABS acceptance.",
           ""]
    for key,value in paths.items():
        if value is not None:
            lines.append(key+": "+str(value))
    lines.append("")
    lines.append("MISSING ITEMS:")
    for item in report["missing"]:lines.append("  "+str(item))
    lines.append("OVERSIZE OMITTED:")
    for item in report["oversize_skipped"]:lines.append("  "+str(item))
    pointer.write_text("\n".join(lines)+"\n",encoding="utf8")
    return report,paths


def path_log_entries(paths,report):
    """Provide deterministic full paths and warnings for the GUI and logfile.

    [REF docs/source/components/gravity/comparison_bundle.py.md]
    """
    entries=[]
    for key,value in paths.items():
        if value is not None:
            entries.append(("EVIDENCE_"+key.upper(),str(value)))
    if report.get("reused_existing_bundle"):
        return entries + [("EVIDENCE_STATUS", "Existing upload ZIP reused for unchanged evidence. Inspect its manifest.")]
    # Log each collected file's exact on-disk source and its archive path.
    # The plain-text index inside the ZIP lists generated CSV derivatives too.
    for item in report["source_files"]:
        entries.append(("EVIDENCE_FILE",
            item["file"]+" | source="+item["source"]))
    for item in report.get("packaged_files",[]):
        entries.append(("EVIDENCE_PACKAGED_PATH",
            item["extracted_path"]))
    # Always print the three core validation gates next to upload paths.
    # Numeric status and missing counts come from the packaged scorecard,
    # never hardcoded from a previous ETABS gravity run.
    card_file=Path(paths["extracted_evidence_folder"])/"GRAVITY_VALIDATION_SCORECARD.json"
    if card_file.is_file():
        import json
        card=json.loads(card_file.read_text(encoding="utf-8"))
        for row in card.get("rows",[]):
            if row.get("key") in ("global","foundation","evidence","beam_weight","joint_volume"):
                entries.append(("GRAVITY_VALIDATION_"+str(row["key"]).upper(),
                    row["label"]+" | "+row["status"]+" | "+
                    json.dumps(row["value"],ensure_ascii=False)))
        entries.append(("GRAVITY_VALIDATION_CONCLUSION",
                        str(card.get("conclusion","UNVERIFIED"))))
    else:
        entries.append(("GRAVITY_VALIDATION_SCORECARD_MISSING",str(card_file)))
    for item in report["missing"]:
        entries.append(("EVIDENCE_MISSING",str(item)))
    for item in report["oversize_skipped"]:
        entries.append(("EVIDENCE_OVERSIZE",str(item)))
    entries.append(("EVIDENCE_STATUS",
        "Upload ZIP ready; inspect manifest. Packaging does not establish "
        "ETABS/OpenSees engineering equivalence."))
    return entries
