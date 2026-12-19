"""Package existing gravity evidence for reproducible ETABS vs OpenSees comparison.

READ ONLY on source files. Does not launch ETABS/OpenSees or infer missing values.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

SELECTED = (
    "OpenSees_Complete_Export_Report_V118.json",
    "OpenSees_Complete_Model_Config_V118.json",
    "ETABS_OpenSees_Beam_Weight_Reconciliation.json",
    "ETABS_OpenSees_Beam_Weight_Reconciliation.csv",
    "ETABS_Beam_Weight_Candidate_Gross_Source.json",
    "ETABS_Native_Assignment_Gravity_Quantity_Audit.json",
    "ETABS_Frame_End_Offset_Weight_Audit.csv",
    "Gravity_Single_Count_Self_Weight_Audit.json",
    "Gravity_Physical_Weight_Modifier_Audit.xlsx",
    "Gravity_Physical_Weight_Modifier_Audit.csv",
    "Gravity_Physical_Weight_Modifier_Audit.json",
    "OpenSees_Joint_Volume_Ownership_Audit.json",
    "Gravity_Slab_Self_Weight_Audit.xlsx",
    "Gravity_Slab_Self_Weight_Audit.csv",
    "Gravity_Slab_Self_Weight_Audit.json",
    "Gravity_Joint_Type_Overlap_Review.xlsx",
    "Gravity_Joint_Type_Overlap_Review.json",
    "Gravity_Joint_Type_Overlap_Review.csv",
    "Gravity_Joint_Type_Overlap_Solids.csv",
    "OpenSees_Joint_Volume_Ownership_Audit.csv",
    "OpenSees_Complete_Model_Data_V118.json",
    "OpenSees_Load_Conversion_Audit.json",
    "LOAD_PATH_AND_DIAPHRAGM_AUDIT_V130.json",
    "Gravity_Storey_Load_Breakdown_V131.csv",
    "Gravity_Source_Load_Detail_V131.csv",
    "Gravity_Profile_ULS.json",
    "Gravity_Profile_SLS.json",
    "OpenSees_Complete_Gravity_Check_V118.json",
    "Gravity_Beam_End_Actions_ULS_V141.csv",
    "Gravity_Beam_End_Actions_SLS_V141.csv",
)
EXTRA = ("ETABS_Nonzero_Reaction_Support_Audit.json",
         "Primary_32_ETABS_OpenSees_Reactions.xlsx",
         "Primary_32_ETABS_OpenSees_Reactions.csv",
         "Primary_32_ETABS_OpenSees_Reactions.json",
         "Gravity_Source_Components_Audit.xlsx",
         "Gravity_Source_Components_Audit.json",
         "Gravity_Source_Components_Detail.csv",
         "Gravity_Source_Components_Totals.csv",
         "Gravity_Joint_Type_Overlap_Review.json",
         "Gravity_Joint_Type_Overlap_Review.csv",
         "Gravity_Joint_Type_Overlap_Review.xlsx",
         "Gravity_Joint_Type_Overlap_Solids.csv",
         "ETABS_Native_Assignment_Gravity_Quantity_Audit.json",
    "Gravity_Joint_Weight_Reconciliation.json",
         "Gravity_Joint_Weight_Scenarios.csv",
         "Gravity_Joint_Weight_By_Solid.csv",
         "Gravity_Original_ETABS_Object_Quantities.csv",
         "Gravity_Recovered_Interface_Resultants.json",
         "Gravity_Result_V110.json", "Gravity_Run_V110.log",
         "Gravity_Results_V110.xlsx", "Gravity_GUI_Actions.log",
         "Gravity_Run_V110.py")

# These exports represent actual gravity responses and review diagnostics.
# A file not present is reported in the manifest, never manufactured.
SOURCE_EXTRA = (
    "Linear_Shell_Stiffness_Audit.json",
    "GRAVITY_SAFE_REVIEW.json",
    "CANDIDATE_PROVENANCE.json",
    "ISOLATED_CANDIDATE_PROVENANCE.json",
    "ETABS_Beam_Material_List_Reviewed.csv",
    "OpenSees_Element_Connectivity.json",
    "OpenSees_Source_Model_Metadata_V118.json",
    "OpenSees_Complete_Gravity_Model.py",
    "OpenSees_ID_and_Support_Audit.xlsx",
    "OpenSees_ID_Lookup.html",
    "OpenSees_Structural_Elements_By_Storey.html",
    "OpenSees_Element_Connectivity_3D.html",
    "OpenSees_Property_Element_Load_Audit_V125.xlsx",
)
DIRECT_EXTRA = (
    "ETABS_Native_Analysis_Logs",
    "ETABS_OpenSees_Direct_Gravity_Comparison.xlsx",
    "ETABS_Gravity_Extraction.log",
    "ETABS_Gravity_Extraction_Events.jsonl",
    "Direct_Gravity_Comparison.json",
    "ETABS_Base_Reactions.csv",
    "ETABS_Fixed_Support_Reactions.csv",
    "ETABS_Support_Displacements.csv",
    "Gravity_Node_Reaction_Comparison.json",
    "Gravity_All_Support_Nodes.csv",
    "Gravity_Top_Node_Discrepancies.csv",
    "Gravity_Node_Reaction_Comparison.xlsx",
    "etabs_gravity.json",
)
DUAL_FILES = (
    "Gravity_Source_Components_Audit.xlsx",
    "Gravity_Source_Components_Audit.json",
    "Gravity_Source_Components_Detail.csv",
    "Gravity_Source_Components_Totals.csv",
    "Gravity_Joint_Type_Overlap_Review.json",
    "Gravity_Joint_Type_Overlap_Review.csv",
    "Gravity_Joint_Type_Overlap_Review.xlsx",
    "Gravity_Joint_Type_Overlap_Solids.csv",
    "Gravity_Joint_Weight_Reconciliation.json",
    "Gravity_Joint_Weight_Scenarios.csv",
    "Gravity_Joint_Weight_By_Solid.csv",
    "Gravity_Original_ETABS_Object_Quantities.csv",
    "Gravity_Result_V110.json",
    "Gravity_Run_V110.log",
    "Gravity_Run_V110.py",
    "Gravity_Results_V110.xlsx",
)
DUAL_COMPARE_FILES = (
    "Gravity_Wall_Base_Strategy_Comparison.json",
    "Gravity_Wall_Base_Strategy_Comparison.xlsx",
    "Gravity_Wall_Base_Nodal_Reaction_Differences.csv",
)
OFFLINE_FILES = (
    "ETABS_OpenSees_Offline_Comparison.xlsx",
    "ETABS_OpenSees_Offline_Comparison.json",
    "ETABS_OpenSees_Offline_Comparison.csv",
)
NODE_COLS = ("tag","x_m","y_m","z_m","ux_m","uy_m","uz_m","rx_rad","ry_rad","rz_rad")
REACT_COLS = ("node_tag","rx_kN","ry_kN","rz_kN")
FORCE_COLS = ("tag","N_i_kN","Vy_i_kN","Vz_i_kN","T_i_kNm","My_i_kNm","Mz_i_kNm",
              "N_j_kN","Vy_j_kN","Vz_j_kN","T_j_kNm","My_j_kNm","Mz_j_kNm")

def digest(path):
    """Compute source SHA256 without changing it.

    [REF docs/review/GRAVITY_ETABS_COMPARISON.md] Source identity requirement.
    """
    from components.shared.file_hashing import sha256_file
    return sha256_file(path)


def _archive_duplicate_aliases(stage):
    """Store byte-identical staged artifacts once and preserve their logical paths."""
    members_by_size = {}
    for path in stage.rglob("*"):
        if path.is_file():
            members_by_size.setdefault(path.stat().st_size, []).append(path.relative_to(stage))
    aliases = []
    secondary_folders = {"all_case_outputs", "primary_32_diagnostic", "single_run_root"}
    for size, members in members_by_size.items():
        if len(members) < 2:
            continue
        canonical = {}
        for relative in sorted(members, key=lambda p: (p.parts[0] in secondary_folders, p.as_posix())):
            path = stage / relative
            checksum = digest(path)
            name = relative.as_posix()
            first = canonical.setdefault(checksum, name)
            if name != first:
                aliases.append(dict(relative_path=name, stored_as=first, bytes=size, sha256=checksum))
                path.unlink()
    return sorted(aliases, key=lambda item: item["relative_path"])


def _csv(path, rows, cols):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=cols,extrasaction="ignore")
        w.writeheader();w.writerows(rows)

def _safe_relative(path, root):
    return path.resolve().is_relative_to(root.resolve())

def _selected_slab_workbook(export_dir):
    """Find a formula workbook bound to this assembled model and configuration."""
    config = export_dir / 'OpenSees_Complete_Model_Config_V118.json'
    model = export_dir / 'OpenSees_Complete_Model_Data_V118.json'
    if not config.is_file() or not model.is_file():
        return None
    from components.gravity.mesh_cases import mesh_identity

    try:
        config_sha = digest(config)
        config_data = json.loads(config.read_text(encoding='utf-8-sig'))
        mesh_label, mesh_size = mesh_identity(config_data)
    except (OSError, ValueError, AttributeError):
        return None
    directory = export_dir / '02_MODEL' / 'SLAB_LOAD_PATH' / mesh_label
    candidates = sorted((directory/'JSON').glob('Slab_Load_Path_*_MANIFEST.json'), reverse=True)
    if not candidates:
        return None
    try:
        model_bytes = model.read_bytes()
        if json.loads(model_bytes.decode('utf-8-sig')).get('config_sha256') != config_sha:
            return None
    except (OSError, ValueError, AttributeError):
        return None
    for manifest in candidates:
        try:
            proof = json.loads(manifest.read_text(encoding='utf-8-sig'))
            if not isinstance(proof,dict):
                continue
            workbook = directory/'EXCEL'/(manifest.name.removesuffix('_MANIFEST.json')+'_V141.xlsx')
            if (not any(path.is_symlink() for path in (manifest, workbook, *workbook.parents))
                    and proof.get('config_sha256') == config_sha
                    and proof.get('mesh_subdivisions') == mesh_size
                    and proof.get('regular_grid_m') == config_data.get('regular_grid_m')
                    and Path(proof['assembled_model']).resolve() == model
                    and Path(proof['workbook']).resolve() == workbook
                    and digest(workbook) == proof.get('workbook_sha256')):
                recorded_model = proof.get('assembled_model_sha256')
                if recorded_model is not None and recorded_model != hashlib.sha256(model_bytes).hexdigest():
                    continue
                return workbook, manifest, recorded_model is not None
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return None


def _current_native_quantity_files(directory):
    from components.inputs.project_output_layout import sha256_file

    manifest_path = directory / "ETABS_NATIVE_QUANTITY_MANIFEST.json"
    if directory.is_symlink() or manifest_path.is_symlink():
        return
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return
    if not isinstance(manifest, dict) or manifest.get("schema") != "etabs-native-quantity-raw-v1":
        return
    yield manifest_path
    entries = manifest.get("table_exports")
    entries = entries if isinstance(entries, list) else []
    metadata = ("table_catalog", "analytical_mesh_api", "analytical_mesh_comparison_file")
    known = {"ETABS_NATIVE_ALL_TABLE_NAMES.json", "ETABS_NATIVE_ANALYTICAL_MESH.json",
             "ETABS_OpenSees_Analytical_Mesh_Comparison.json"}
    for entry in [*entries, *(manifest.get(key) for key in metadata)]:
        if not isinstance(entry, dict):
            continue
        name, digest = entry.get("file"), entry.get("sha256")
        if not isinstance(name, str) or (name not in known and
                re.fullmatch(r"etabs_table_[0-9a-f]{16}\.csv", name) is None):
            continue
        path = directory / name
        try:
            if not path.is_symlink() and path.is_file() and sha256_file(path) == digest:
                yield path
        except OSError:
            continue


def _dual_gravity_input_identity(selected, candidate, topology_sha):
    """Compare recorded input identity; not native source equivalence.

    [REF docs/source/components/gravity/comparison_bundle.py.md]
    A legacy pair with no hashes can be reviewed only as unbound evidence.
    """
    if selected.get('gravity_profile')!='GRAVITY_1.0D_1.0L':
        raise ValueError('Selected result is not full gravity')
    script=selected.get('model_script')
    other=candidate.get('model_script')
    if not isinstance(script,str) or not script.strip() or not isinstance(other,str) or script.replace('\\','/').casefold()!=other.replace('\\','/').casefold():
        raise ValueError('76-point baseline belongs to a different model path')
    expected=selected.get('report',{}).get('applied_vertical_load_kN')
    actual=candidate.get('report',{}).get('applied_vertical_load_kN')
    if expected is None or actual is None or not abs(float(expected)-float(actual))<=max(1e-5,abs(float(expected))*1e-8):
        raise ValueError('76-point baseline applied load differs')
    keys=('model_sha256','model_input_sha256')
    if not any(key in run for run in (selected,candidate) for key in keys):
        return 'LEGACY_UNBOUND_DIAGNOSTIC'
    fingerprints=selected.get('model_input_sha256')
    script_sha=selected.get('model_sha256')
    if not isinstance(fingerprints,dict) or fingerprints!=candidate.get('model_input_sha256') or script_sha!=candidate.get('model_sha256'):
        raise ValueError('76-point baseline recorded model input hashes differ or are missing')
    required=(script.replace('\\','/').rsplit('/',1)[-1],
              'OpenSees_Complete_Model_Data_V118.json',
              'OpenSees_Complete_Model_Config_V118.json',
              'OpenSees_Element_Connectivity.json')
    if any(not isinstance(fingerprints.get(key),str) or re.fullmatch(r'[a-f0-9]{64}',fingerprints[key]) is None for key in required):
        raise ValueError('76-point baseline lacks required recorded input hashes')
    if fingerprints[required[0]]!=script_sha or fingerprints[required[-1]]!=topology_sha:
        raise ValueError('76-point baseline script or selected topology hash differs')
    return 'RECORDED_INPUT_SHA_MATCH_TOPOLOGY_VERIFIED'


def _review_matches(audit, output_dir, zip_dir, base_name):
    """Find an intact published revision with the same material evidence.

    [REF docs/source/components/gravity/comparison_bundle.py.md]
    """
    from components.inputs.export_mirror import is_linked_path

    for folder in sorted(output_dir.glob(base_name + "*"), reverse=True):
        if (not re.fullmatch(re.escape(base_name) + r"(?:_V\d+)?", folder.name)
                or not folder.is_dir() or is_linked_path(folder)):
            continue
        manifest = folder / "EVIDENCE_MANIFEST.json"
        archive = zip_dir / (folder.name + ".zip")
        if not manifest.is_file() or not archive.is_file() or any(map(is_linked_path, (manifest, archive))):
            continue
        try:
            encoded = manifest.read_bytes()
            prior = json.loads(encoded)
            if (prior.get("review_content_sha256") != audit["review_content_sha256"]
                    or prior.get("output_folder") != str(folder) or prior.get("output_zip") != str(archive)):
                continue
            notes = ("EVIDENCE_FILE_PATHS.txt", "README_UPLOAD_FIRST.txt", "REVIEW_76_NODES_FIRST.txt")
            packaged = prior["packaged_files"]
            expected_files = {manifest.name, *notes, *(item["relative_path"] for item in packaged)}
            if len(expected_files) != len(packaged) + len(notes) + 1:
                continue
            entries = list(folder.rglob("*"))
            if any(is_linked_path(entry) for entry in entries):
                continue
            if {entry.relative_to(folder).as_posix() for entry in entries
                    if entry.is_file()} != expected_files:
                continue
            with zipfile.ZipFile(archive) as bundle:
                prefix = folder.name + "/"
                names = bundle.namelist()
                if (len(names) != len(expected_files)
                        or set(names) != {prefix + name for name in expected_files}):
                    continue
                if bundle.read(prefix + manifest.name) != encoded:
                    continue
                if any(is_linked_path(folder/name) or (folder/name).read_bytes() != bundle.read(prefix + name)
                       for name in notes):
                    continue
                for item in packaged:
                    member = folder / item["relative_path"]
                    if (not member.is_relative_to(folder) or ".." in member.parts
                            or any(is_linked_path(part) for part in (member, *member.parents)
                                   if part.is_relative_to(folder))
                            or digest(member) != item["sha256"]):
                        break
                    with bundle.open(prefix + item["relative_path"]) as archived:
                        if hashlib.file_digest(archived, "sha256").hexdigest() != item["sha256"]:
                            break
                else:
                    return dict(prior, reused_existing_bundle=True), archive
        except (OSError, ValueError, TypeError, AttributeError, KeyError, RuntimeError, zipfile.BadZipFile):
            continue
    return None


def export_bundle(export_dir, gravity_dir, output_dir, *, etabs_json=None,
                  max_file_mb=40, dual_run_dir=None, comparison_root=None,
                  zip_output_dir=None):
    """Save an uploadable ZIP and an uncompressed evidence folder.

    [REF docs/review/GRAVITY_ETABS_COMPARISON.md] Required same-model case evidence.
    [REF components/validation/etabs_comparison.py collect] No inferred equality.
    Mandatory field presence is audited; absent ETABS results remain MISSING.
    Model and limit-state comparison must be reviewed independently.
    """
    export_dir=Path(export_dir).expanduser().resolve()
    gravity_dir=Path(gravity_dir).expanduser().resolve()
    output_dir=Path(output_dir).expanduser().resolve()
    comparison_root=Path(comparison_root).expanduser().resolve() if comparison_root else gravity_dir
    if not export_dir.is_dir() or not gravity_dir.is_dir():
        raise FileNotFoundError("Select existing ETABS-export and OpenSees gravity-result directories")
    if output_dir in (export_dir,gravity_dir):
        raise ValueError("Use a dedicated comparison output subfolder, not the source root")
    if not output_dir.is_relative_to(export_dir) and not output_dir.is_relative_to(gravity_dir):
        # Other output locations (e.g. D:/Thesis/Gravity_Comparison) are permitted.
        pass
    if not isinstance(max_file_mb,(int,float)) or max_file_mb<=0:
        raise ValueError("max_file_mb must be positive")
    result=gravity_dir/"Gravity_Result_V110.json"
    if not result.is_file():
        raise FileNotFoundError("OpenSees gravity result missing: "+str(result))
    payload=json.loads(result.read_text(encoding="utf-8-sig"))
    if not isinstance(payload,dict):
        raise ValueError("Gravity_Result_V110.json must contain a JSON object")
    if not payload.get("ok"):
        raise ValueError("Gravity result does not report a successful solver run; preserve failure log separately")
    if dual_run_dir is not None:
        dual_run_dir=Path(dual_run_dir).expanduser().resolve()
        if not dual_run_dir.is_dir():
            raise FileNotFoundError("Dual-run folder missing: "+str(dual_run_dir))
    if etabs_json is not None:
        etabs_json=Path(etabs_json).expanduser().resolve()
        if not etabs_json.is_file() or etabs_json.suffix.lower()!=".json":
            raise FileNotFoundError("Selected ETABS result JSON missing")
        # Prevent importing an unrelated arbitrary source file through guesswork.
        doc=json.loads(etabs_json.read_text(encoding="utf-8-sig"))
        if not isinstance(doc,dict):
            raise ValueError("ETABS JSON must be an object")
    # Build in staging area; existing bundle is never overwritten by failed exports.
    output_dir.mkdir(parents=True,exist_ok=True)
    from components.inputs.output_contract import stage_new_report_bundle
    from components.inputs.review_zip_paths import ensure_review_zip_directory
    zip_dir=ensure_review_zip_directory(zip_output_dir or output_dir)
    # Reserve matching names for the review folder and ZIP. Leave previous revisions intact.
    base_name="Gravity_ETABS_OpenSees_Evidence"
    bundle_name=base_name
    rev=1
    while os.path.lexists(output_dir/bundle_name) or os.path.lexists(zip_dir/(bundle_name+".zip")):
        rev+=1
        bundle_name=base_name+f"_V{rev:02d}"
    dest=output_dir/bundle_name
    files=[];missing=[];oversize=[]
    with tempfile.TemporaryDirectory(prefix="gravity_bundle_",dir=output_dir) as tmp:
        stage=Path(tmp)/bundle_name
        stage.mkdir()
        # Include a self-contained engineering interpretation guide in the
        # SAME review folder and ZIP, not only in the source repository.
        # [REF docs/source/components/model/physical_weight_modifiers.py.md]
        source_guide = (
            "# Gravity source-weight / stiffness / seismic-mass evidence\n\n"
            "Physical dead weight = source geometric member volume × original "
            "material weight density; this is NOT reduced by cracked EI, EA, "
            "GJ or shell f/m stiffness factors.\n\n"
            "Original ETABS frame and shell MASS and WEIGHT modifiers are "
            "separate from stiffness factors; section and object values "
            "must be checked independently. Any nonunity WEIGHT modifier "
            "blocks 100%-physical-weight ETABS equivalence.\n\n"
            "For full 1.0D+1.0L reference use 100% original physical "
            "self-weight and assigned floor/roof live. Seismic mass fractions "
            "are a different ledger. Never scale original applied gravity "
            "based on 32/76/97 support reactions.\n\n"
            "Read these bundle documents in sequence:\n"
            "1. source/Gravity_Physical_Weight_Modifier_Audit.xlsx\n"
            "2. source/Gravity_Single_Count_Self_Weight_Audit.json\n"
            "3. source/Gravity_Slab_Self_Weight_Audit.xlsx\n"
            "4. source/Gravity_Joint_Type_Overlap_Review.xlsx\n"
            "5. source/ETABS_OpenSees_Beam_Weight_Reconciliation.json\n"
            "6. opensees/Gravity_Source_Components_Audit.xlsx (or a dual case)\n"
            "7. opensees/Gravity_Result_V110.json and the 32/76/97 support comparison\n"
            "8. EVIDENCE_MANIFEST.json / EVIDENCE_FILE_PATHS.txt for missing files.\n\n"
            "References:\n"
            "- NBC105:2025 3.4 Table 3-1; 5.2 Table 5-1; 3.6: "
            "https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf\n"
            "- CSI stiffness vs mass/weight modifiers: "
            "https://docs.csiamerica.com/help-files/etabs/Menus/Define/Property_Stiffness_Modification_Factors_Form.htm\n"
            "- CSI frame GetModifiers: "
            "https://docs.csiamerica.com/help-files/etabs-api-2016/html/a1bbbe54-46b4-cb9b-ed83-713b4c9328c1.htm\n"
            "- CSI area property GetModifiers: "
            "https://docs.csiamerica.com/help-files/etabs-api-2016/html/1a82e2fa-47bc-0196-1e52-79559c5b7d5b.htm\n"
            "- OpenSeesPy shell element: "
            "https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html\n\n"
            "ENGINEERING STATUS: successful gravity equilibrium is not "
            "ETABS-source equivalent weight, stiffness or load path acceptance.\n"
        )
        guide = stage/"GRAVITY_WEIGHT_ENGINEERING_GUIDE.md"
        guide.write_text(source_guide,encoding="utf-8")
        files.append({"file":guide.name,"source":"generated by evidence bundler",
            "bytes":guide.stat().st_size,"sha256":digest(guide)})
        def add(src,arc,required=False):
            src=Path(src)
            if not src.is_file():
                missing.append({"file":arc,"required":required})
                return False
            if src.stat().st_size>max_file_mb*1024*1024:
                # A full model-data or ID-mapping JSON can be highly
                # compressible. Try a *lossless* nested ZIP before dropping
                # source evidence on the per-file size limit.
                essential={
                    "source/OpenSees_Complete_Model_Data_V118.json",
                    "source/OpenSees_Element_Connectivity.json",
                    "source/OpenSees_Source_Model_Metadata_V118.json",
                }
                if arc in essential:
                    nested_arc="source/compressed_originals/"+src.name+".zip"
                    compressed=stage/nested_arc
                    compressed.parent.mkdir(parents=True,exist_ok=True)
                    with zipfile.ZipFile(compressed,"w",
                        compression=zipfile.ZIP_DEFLATED,
                        compresslevel=6) as container:
                        container.write(src,arcname=src.name)
                    if compressed.stat().st_size<=max_file_mb*1024*1024:
                        files.append({"file":nested_arc,"source":str(src),
                                      "bytes":compressed.stat().st_size,
                                      "original_bytes":src.stat().st_size,
                                      "original_sha256":digest(src),
                                      "representation":"LOSSLESS_NESTED_ZIP"})
                        return True
                    compressed.unlink()
                oversize.append({"file":arc,"size_bytes":src.stat().st_size,
                                 "sha256":digest(src),"original_path":str(src),
                                 "reason":"Source exceeds maximum size even after optional lossless compression"})
                return False
            target=stage/arc
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,target)
            files.append({"file":arc,"source":str(src),"bytes":target.stat().st_size,
                          "sha256":digest(target)})
            return True
        for name in SELECTED+SOURCE_EXTRA:
            add(export_dir/name,"source/"+name)
        slab = _selected_slab_workbook(export_dir)
        if slab:
            workbook, manifest, model_bound = slab
            scope = 'current' if model_bound else 'legacy_config_bound'
            for file in (workbook, manifest):
                add(file, 'source/slab_load_path/'+scope+'/'+file.name)
        else:
            add(export_dir/'Slab_Load_Path_Formulas_V141.xlsx', 'source/Slab_Load_Path_Formulas_V141.xlsx')
        for name in EXTRA:
            # The central root log is included separately; a dual run has
            # no reason to have another copy inside each case subfolder.
            if name=="Gravity_GUI_Actions.log" and comparison_root!=gravity_dir:
                continue
            if name != "Gravity_GUI_Actions.log" or (gravity_dir/name).is_file():
                add(gravity_dir/name,"opensees/"+name,required=name=="Gravity_Result_V110.json")
        # The selected run may be the 76-node source-support case even when
        # the newest primary 32-node diagnostic is stored in a timestamped
        # Gravity_Reaction_Diagnostic folder. Preserve that solved case under
        # its own archive namespace; never substitute its reactions for the
        # 76-source or 97-continuous results.
        from components.gravity.output_ownership import section
        from components.gravity.three_case_comparison import latest_case_comparison
        selected_comparison=latest_case_comparison(comparison_root,result,
            payload.get('model_script'),payload.get('gravity_profile'),digest(result))
        if selected_comparison is not None:
            for file in sorted(selected_comparison.iterdir()):
                if file.is_file() and not file.is_symlink():
                    add(file,'saved_support_comparison/'+file.name)
        diag_base=section(comparison_root,"SOLVER")/"ETABS_NONZERO_REACTION_DIAGNOSTIC"/"GRAVITY_1.0D_1.0L"
        if not diag_base.is_dir():
            diag_base=comparison_root/"Gravity_Reaction_Diagnostic"
        if diag_base.is_dir():
            candidates=[]
            for candidate in diag_base.iterdir():
                result_file=candidate/"Gravity_Result_V110.json"
                if not candidate.is_dir() or not result_file.is_file():
                    continue
                try:
                    result_doc=json.loads(result_file.read_text(encoding="utf-8-sig"))
                    if (result_doc.get("ok") is True and
                            result_doc.get("model_script") == payload.get("model_script") and
                            result_doc.get("wall_support_strategy") ==
                            "ETABS_NONZERO_REACTION_DIAGNOSTIC" and
                            result_doc.get("gravity_profile") ==
                            "GRAVITY_1.0D_1.0L"):
                        candidates.append(candidate)
                except (OSError,ValueError,TypeError):
                    continue
            if candidates:
                latest=max(candidates,key=lambda p:(p.stat().st_mtime_ns,str(p)))
                for name in EXTRA:
                    if name!="Gravity_GUI_Actions.log":
                        # Do not record missing optional files here: the
                        # primary diagnosis may be generated by an older run.
                        if (latest/name).is_file():
                            add(latest/name,"primary_32_diagnostic/"+name)
                for name in ("Gravity_Reaction_Diagnostic_Comparison.json",
                             "Gravity_Reaction_Diagnostic_Comparison.xlsx"):
                    if (latest/name).is_file():
                        add(latest/name,"primary_32_diagnostic/"+name)
        if comparison_root != gravity_dir:
            root_gui_log=section(comparison_root,"LOGS")/"Gravity_GUI_Actions.log"
            if not root_gui_log.is_file():
                root_gui_log=comparison_root/"Gravity_GUI_Actions.log"
            if root_gui_log.is_file():
                add(root_gui_log,"gravity_workflow/Gravity_GUI_Actions.log")
            # Keep a separately executed single gravity run for provenance
            # rather than replacing it with a newer dual-support run.
            for name in EXTRA:
                if name!="Gravity_GUI_Actions.log" and (comparison_root/name).is_file():
                    add(comparison_root/name,"single_run_root/"+name)
            for candidate in sorted(comparison_root.iterdir()):
                if candidate.is_file() and candidate.name.startswith("Gravity_") and (
                    candidate.suffix.lower() in (".png",".pdf",".svg")):
                    add(candidate,"single_run_root/figures/"+candidate.name)
        # Existing gravity figures and failure diagnostics are carried over
        # without allowing unbounded recursive ingestion of model exports.
        for candidate in sorted(gravity_dir.iterdir()):
            if candidate.is_file() and (
                (candidate.suffix.lower() in (".pdf",".png",".svg") and
                 candidate.name.startswith("Gravity_")) or
                candidate.name.startswith("Gravity_Failure_Diagnostics_")):
                add(candidate,"opensees/figures_and_diagnostics/"+candidate.name)
        response=gravity_dir/"Gravity_Response"
        if response.is_dir():
            for candidate in sorted(response.rglob("*")):
                if candidate.is_file():
                    add(candidate,"opensees/Gravity_Response/"+candidate.relative_to(response).as_posix())
        if dual_run_dir is not None:
            for mode in ("ETABS_SOURCE_SUPPORTS","CONTINUOUS_WALL_BASE_FIXED"):
                case=dual_run_dir/mode
                for name in DUAL_FILES:
                    add(case/name,"wall_base_comparison/"+mode+"/"+name,
                        required=name=="Gravity_Result_V110.json")
                if case.is_dir():
                    for candidate in sorted(case.iterdir()):
                        if candidate.is_file() and candidate.name.startswith("Gravity_") and (
                            candidate.suffix.lower() in (".png",".pdf",".svg")):
                            add(candidate,"wall_base_comparison/"+mode+"/figures/"+candidate.name)
            for name in DUAL_COMPARE_FILES:
                add(dual_run_dir/name,"wall_base_comparison/"+name,required=True)
            offline=dual_run_dir/"ETABS_Full_Table_Offline_Comparison"
            if offline.is_dir():
                for candidate in sorted(offline.rglob("*")):
                    if candidate.is_file():
                        add(candidate,"offline_etabs/"+candidate.relative_to(offline).as_posix())
            else:
                missing.append({"file":"offline_etabs/","required":False,
                                "reason":"Offline ETABS comparison not run"})

        # Include ALL actual outputs from the selected and dual solver runs
        # under their corresponding case folders. A fixed historic list of
        # filenames omits later recorder/diagnostic formats. Do not traverse
        # the entire project, the source EDB, or the upload folder itself.
        allowed_run_suffixes={
            ".json",".csv",".xlsx",".xlsm",".png",".pdf",
            ".html",".txt",".log",".py",".jsonl"}
        run_roots=[("selected_gravity_full",gravity_dir)]
        if dual_run_dir is not None:
            run_roots.extend([
                ("source_76_full",dual_run_dir/"ETABS_SOURCE_SUPPORTS"),
                ("continuous_97_full",dual_run_dir/"CONTINUOUS_WALL_BASE_FIXED")])
        existing_sources={item.get("source") for item in files}
        from components.inputs.export_mirror import is_linked_path
        skipped_sections = {"00_PROCESSING_METADATA", "06_REVIEW", "07_EXPORT_ZIP",
                            "ETABS_Native_Quantity_Tables", "Gravity_Evidence", "Gravity_Evidence_Upload"}
        for label,run_root in run_roots:
            if not run_root.is_dir():continue
            for dirname, dirs, filenames in os.walk(run_root, followlinks=False):
                directory = Path(dirname)
                dirs[:] = [name for name in sorted(dirs)
                           if len(directory.relative_to(run_root).parts) < 4
                           and name not in skipped_sections and directory/name not in (output_dir, zip_dir)
                           and not is_linked_path(directory/name)]
                for name in sorted(filenames):
                    candidate = directory/name
                    # A legacy flat run can share the workspace with the
                    # upload pointer, which changes after every publication.
                    if (candidate.suffix.lower() not in allowed_run_suffixes or name.endswith(".processing.json")
                            or name == "LATEST_GRAVITY_UPLOAD.txt"
                            or str(candidate) in existing_sources or is_linked_path(candidate)):
                        continue
                    rel = candidate.relative_to(run_root)
                    add(candidate,"all_case_outputs/"+label+"/"+rel.as_posix())
                    existing_sources.add(str(candidate))
        # Optional absent legacy outputs are not missing observed results.
        # Retain their exact names as metadata, without fabricating files.
        # Direct ETABS extraction is saved beside the OpenSees gravity output.
        # Include current comparison evidence in the same archive when present.
        direct=gravity_dir/"Gravity_ETABS_OpenSees_Direct"
        if not direct.is_dir():
            direct=comparison_root/"Gravity_ETABS_OpenSees_Direct"
        for name in ("OpenSees_Applied_Nodal_Gravity_By_Pattern.csv",
                     "OpenSees_Applied_Nodal_Gravity_Summary.json",
                     "Gravity_Node_Reaction_Comparison.json",
                     "Gravity_All_Support_Nodes.csv",
                     "Gravity_All_Model_Nodes.csv",
                     "Gravity_Top_Node_Discrepancies.csv",
                     "Gravity_Node_Reaction_Comparison.xlsx",
                     "ETABS_Gravity_Extraction.log",
                     "ETABS_Gravity_Extraction_Events.jsonl",
                     "Direct_Gravity_Comparison.json",
                     "ETABS_Base_Reactions.csv",
                     "ETABS_Fixed_Support_Reactions.csv",
                     "ETABS_Support_Displacements.csv",
                     "ETABS_OpenSees_Direct_Gravity_Comparison.xlsx"):
            if direct.is_dir():
                add(direct/name,"direct_comparison/"+name)
        if direct.is_dir():
            native=direct/"ETABS_Native_Analysis_Logs"
            if native.is_dir():
                for candidate in sorted(native.rglob("*")):
                    if candidate.is_file():
                        add(candidate,"direct_comparison/native_analysis_logs/"+
                            candidate.relative_to(native).as_posix())
        # Preserve every native ETABS table rather than only a hard-coded
        # 'Material List' filename: ETABS versions use different keys.
        native_quantities=direct/"ETABS_Native_Quantity_Tables"
        native_quantity_files = list(_current_native_quantity_files(native_quantities))
        if native_quantity_files:
            for file in native_quantity_files:
                add(file, "direct_comparison/ETABS_Native_Quantity_Tables/"+file.name)
        else:
            missing.append({
                "file":"direct_comparison/ETABS_Native_Quantity_Tables/",
                "required":False,
                "reason":"Current ETABS native extraction manifest unavailable"
            })
        eq_native=direct/"ETABS_EQ_PDelta_Native"
        if eq_native.is_dir():
            for file in sorted(eq_native.glob("*")):
                if file.is_file():
                    add(file,"direct_comparison/ETABS_EQ_PDelta_Native/"+file.name)
        else:
            missing.append({
                "file":"direct_comparison/ETABS_EQ_PDelta_Native/",
                "required":False,
                "reason":"Optional saved ETABS EQX/EQY PDelta native extraction not run",
            })
        if etabs_json is None and (direct/"etabs_gravity.json").is_file():
            etabs_json=direct/"etabs_gravity.json"

        # Always export the OpenSees applied nodal load ledger even when
        # the live ETABS API comparison is unavailable. This uses the exact
        # source patterns, not inferred loads from support reactions.
        try:
            from components.validation.gravity_node_comparison import export_opensees_applied_nodal_loads
            summary=export_opensees_applied_nodal_loads(
                export_dir/"OpenSees_Complete_Model_Data_V118.json",
                stage/"opensees")
        except (FileNotFoundError,ValueError,KeyError,TypeError) as exc:
            missing.append({"file":"opensees/OpenSees_Applied_Nodal_Gravity_By_Pattern.csv",
                            "required":False,"reason":str(exc)})
        offline_native_index=(dual_run_dir/"ETABS_Full_Table_Offline_Comparison"/
                              "OFFLINE_GRAVITY_32_76_97_INDEX.json"
                              if dual_run_dir is not None else None)
        has_offline=(offline_native_index is not None and
                     offline_native_index.is_file())
        from components.gravity.etabs_reaction_support_filter import MODE, matched_primary_32_workbook_comparison
        primary_scope = payload.get('wall_support_strategy') == MODE
        has_primary_workbook = matched_primary_32_workbook_comparison(gravity_dir,payload) is not None
        if etabs_json:
            add(etabs_json,"etabs/etabs_gravity.json",required=True)
        elif has_primary_workbook:
            missing.append({"file":"etabs/etabs_gravity.json","required":False,
                            "reason":"Primary 32 workbook-derived FZ comparison supplied under opensees; native COM JSON is optional for that screening"})
        elif has_offline:
            # Offline original full-table ETABS evidence is independent of
            # COM extraction; no fictional ETABS gravity JSON is created.
            # Still record the missing *format* as optional because the
            # native offline workbook and source hashes are packaged.
            missing.append({"file":"etabs/etabs_gravity.json","required":False,
                            "reason":"ETABS COM JSON absent; completed original "
                                     "ETABS full-table offline evidence supplied "
                                     "under offline_etabs; point mapping and "
                                     "engineering equivalence require review"})
        else:
            missing.append({"file":"etabs/etabs_gravity.json","required":True,
                            "reason":"No ETABS gravity JSON or completed offline "
                                     "full-table comparison selected"})
        # V161: always produce the original 76-support node inventory, even
        # when the native ETABS API cannot read old analysis results.
        # Unavailable ETABS reactions remain blank; no false validation PASS.
        try:
            from components.validation.gravity_node_comparison import (
                export_fixed_source_support_reactions)
            topology_path=export_dir/"OpenSees_Element_Connectivity.json"
            topology_bytes=topology_path.read_bytes()
            source_topology=json.loads(topology_bytes.decode("utf-8-sig"))
            topology_sha=hashlib.sha256(topology_bytes).hexdigest()
            etabs_source=(json.loads(etabs_json.read_text(encoding="utf-8-sig"))
                          if etabs_json is not None and etabs_json.is_file() else None)
            # The selected result may be the 32-support diagnostic. Its
            # reactions MUST NOT stand in for the genuine 76-source-support
            # solution when both are present in the comparison archive.
            audit_payload=payload
            audit_case_source="selected_gravity_result"
            input_identity="SELECTED_RESULT_NOT_INDEPENDENTLY_SOURCE_VERIFIED"
            if dual_run_dir is not None:
                source_case=dual_run_dir/"ETABS_SOURCE_SUPPORTS"/"Gravity_Result_V110.json"
                if source_case.is_file():
                    candidate=json.loads(source_case.read_text(encoding="utf-8-sig"))
                    if (not isinstance(candidate,dict) or candidate.get("ok") is not True or
                        candidate.get("wall_support_strategy")!="ETABS_SOURCE_SUPPORTS" or
                        candidate.get("gravity_profile")!="GRAVITY_1.0D_1.0L" or
                        not isinstance(candidate.get("reactions"),list) or
                        len(candidate["reactions"])!=76):
                        raise ValueError("Invalid 76-point diagnostic baseline; no substitution")
                    input_identity=_dual_gravity_input_identity(payload,candidate,topology_sha)
                    audit_payload=candidate
                    audit_case_source="dual_run/ETABS_SOURCE_SUPPORTS"
                    if input_identity=="LEGACY_UNBOUND_DIAGNOSTIC":
                        missing.append({"file":"node_audit_76/SOLVER_INPUT_SHA256",
                            "required":True,"reason":"Legacy diagnostic pair has no recorded solver input hashes; source identity is unverified."})
            audit76=export_fixed_source_support_reactions(
                stage/"node_audit_76",audit_payload,source_topology,etabs_source)
            audit76["selected_result_source"]=audit_case_source
            audit76["solver_input_identity"]=input_identity
            # The output of export_fixed_source_support_reactions is generated
            # before these provenance annotations; update saved JSON only.
            audit_path=stage/"node_audit_76"/"Gravity_76_Source_Support_Reactions.json"
            audit_path.write_text(json.dumps(audit76,indent=2,allow_nan=False),
                                  encoding="utf-8")
            if audit76["missing_or_unverified"]:
                missing.append({"file":"node_audit_76/ETABS_REACTION_MATCHES",
                    "required":not primary_scope or audit_case_source=="dual_run/ETABS_SOURCE_SUPPORTS",
                    "reason":str(audit76["missing_or_unverified"])+
                         " of 76 source support points unverified; actual case="+
                         audit_case_source+"; see status per row."})
            elif audit76.get("etabs_zero_opensees_nonzero_count",0):
                # A known physical disagreement is NOT a missing file. Record
                # as an explicit non-acceptance gate, not a packaging failure.
                missing.append({"file":"node_audit_76/ETABS_ZERO_VS_OPENSEES_NONZERO",
                    "required":True,"type":"ENGINEERING_MISMATCH",
                    "reason":str(audit76["etabs_zero_opensees_nonzero_count"])+
                        " ETABS zero-Rz points have nonzero OpenSees source "
                        "support reactions. Investigate ETABS internal auto-mesh "
                        "and source boundary conditions; no reaction was altered."})
        except (OSError,ValueError,TypeError,KeyError,ImportError) as exc:
            missing.append({"file":"node_audit_76/Gravity_76_Source_Support_Reactions.csv",
                "required":not primary_scope or dual_run_dir is not None,
                "reason":type(exc).__name__+": "+str(exc)})
        for key,cols in (("nodes",NODE_COLS),("reactions",REACT_COLS),("local_forces",FORCE_COLS)):
            entries=payload.get(key)
            if not isinstance(entries,list) or not entries:
                missing.append({"file":f"opensees/{key}.csv","required":True,
                                "reason":"Gravity JSON lacks nonempty "+key})
            else:
                if any(not isinstance(x,dict) for x in entries):
                    raise ValueError(key+" requires list of objects")
                _csv(stage/"opensees"/(key+".csv"),entries,cols)
        if isinstance(payload.get("reactions"),list) and payload["reactions"]:
            try:
                rz=sum(float(x["rz_kN"]) for x in payload["reactions"])
                applied=float(payload["report"].get("applied_vertical_load_kN",
                          payload["report"].get("total_downward_load_kN")))
                error=abs(rz-applied)/abs(applied)*100 if applied else None
            except (KeyError,TypeError,ValueError,ZeroDivisionError):
                rz=applied=error=None
        else:
            rz=applied=error=None
        model=export_dir/"OpenSees_Complete_Model_Data_V118.json"
        model_hash=digest(model) if model.is_file() else None
        # Write an explicit NOT VALIDATED/SCREENING verdict for every upload,
        # including both gravity discrepancies and all optional omissions.
        # Read only original local evidence; never infer missing ETABS values.
        from components.gravity.validation_scorecard import (
            create_gravity_scorecard,save_gravity_scorecard)
        scorecard=create_gravity_scorecard(
            export_dir,gravity_dir,comparison_root,missing,oversize)
        save_gravity_scorecard(stage,scorecard)
        archive_aliases = _archive_duplicate_aliases(stage)
        stored_as = {item["relative_path"]: item["stored_as"] for item in archive_aliases}
        for item in files:
            if item["file"] in stored_as:
                item["stored_as"] = stored_as[item["file"]]
        # Record all generated CSVs and original files, including derivatives
        # that were not copied via add(). Every member is inside the upload ZIP.
        package_members=sorted(
            [dict(relative_path=file.relative_to(stage).as_posix(),
                  extracted_path=str(dest/file.relative_to(stage)),
                  bytes=file.stat().st_size, sha256=digest(file))
             for file in stage.rglob("*") if file.is_file()],
            key=lambda item:item["relative_path"])
        audit={"schema":"gravity-comparison-evidence-v2",
               "status":"EVIDENCE_EXPORT_ONLY_NOT_ENGINEERING_EQUIVALENCE",
               "source_export_dir":str(export_dir),"source_gravity_dir":str(gravity_dir),
               "dual_run_dir":str(dual_run_dir) if dual_run_dir else None,
               "comparison_root":str(comparison_root),
               "source_model_sha256":model_hash,"source_etabs_json":str(etabs_json) if etabs_json else None,
               "source_files":files,"missing":missing,"oversize_skipped":oversize,
               "missing_required_count":sum(bool(x.get("required")) for x in missing),
               "not_produced_optional_count":sum(not bool(x.get("required")) for x in missing),
               "missing_required": [x for x in missing if x.get("required")],
               "not_produced_optional": [x for x in missing if not x.get("required")],
               "missing_is_not_synonymous_with_packaging_failure":True,
               "packaged_files":package_members,
               "archive_aliases":archive_aliases,
               "output_zip":str(zip_dir/(bundle_name+".zip")),
               "output_folder":str(dest),
               "node_count":len(payload.get("nodes",[])) if isinstance(payload.get("nodes"),list) else None,
               "reaction_count":len(payload.get("reactions",[])) if isinstance(payload.get("reactions"),list) else None,
               "beam_local_force_records":len(payload.get("local_forces",[])) if isinstance(payload.get("local_forces"),list) else None,
               "openSees_support_rz_kN":rz,"openSees_expected_applied_kN":applied,
               "openSees_equilibrium_error_pct":error,
               "compare_verified":False,
               "limitations":["File presence and source hashes do not prove a matching EDB, load combination, stiffness or coordinate convention.",
                              "Local beam force responses require compatible tags/local-axis definitions.",
                              "Shell forces, wall section forces, detailed applied patterns and ETABS per-story reactions are missing unless separately supplied."]}
        audit["validation_scorecard"]=dict(
            file="GRAVITY_VALIDATION_SCORECARD.json",
            conclusion=scorecard["conclusion"],
            unresolved_gates=scorecard["unresolved_gates"])
        # The live GUI log includes package announcements. The generated Excel
        # file contains Office timestamps, and its values are in the CSV/JSON.
        copied = {item["file"] for item in files}
        content = [str(export_dir), str(gravity_dir), str(dual_run_dir), str(comparison_root), missing, oversize,
                   sorted((item["file"], item["source"], item.get("original_sha256", item.get("sha256")))
                          for item in files if not item["file"].endswith("/Gravity_GUI_Actions.log")),
                   [(item["relative_path"], item["sha256"]) for item in package_members
                    if item["relative_path"] not in copied
                    and item["relative_path"] != "node_audit_76/Gravity_76_Source_Support_Reactions.xlsx"]]
        audit["review_content_sha256"] = hashlib.sha256(json.dumps(content, sort_keys=True).encode("utf-8")).hexdigest()
        published = _review_matches(audit, output_dir, zip_dir, base_name)
        if published is not None:
            return published
        (stage/"EVIDENCE_MANIFEST.json").write_text(json.dumps(audit,indent=2,allow_nan=False),encoding="utf-8")
        with (stage/"EVIDENCE_FILE_PATHS.txt").open("w",encoding="utf8") as stream:
            stream.write("GRAVITY EVIDENCE INPUTS AND PACKAGE FILES\n")
            stream.write("UPLOAD ZIP: "+str(zip_dir/(bundle_name+".zip"))+"\n")
            stream.write("EXTRACTED REVIEW FOLDER: "+str(dest)+"\n")
            stream.write("SOURCE EXPORT: "+str(export_dir)+"\n")
            stream.write("GRAVITY ROOT: "+str(gravity_dir)+"\n")
            stream.write("DUAL RUN: "+str(dual_run_dir or "NOT SUPPLIED")+"\n")
            stream.write("COMPARISON ROOT: "+str(comparison_root)+"\n")
            stream.write("PACKAGED FILES:\n")
            for item in files:
                stream.write("  "+item["file"]+" <- "+item["source"]+"\n")
            stream.write("BYTE-IDENTICAL ALIASES (logical path -> stored member):\n")
            for item in archive_aliases:
                stream.write("  "+item["relative_path"]+" -> "+item["stored_as"]+"\n")
            stream.write("GENERATED AND COPIED PACKAGE MEMBERS:\n")
            for item in package_members:
                stream.write("  "+item["extracted_path"]+"\n")
            stream.write("MISSING FILES:\n")
            for item in missing:stream.write("  "+str(item)+"\n")
            stream.write("OVERSIZE OMITTED:\n")
            for item in oversize:stream.write("  "+str(item)+"\n")
        (stage/"REVIEW_76_NODES_FIRST.txt").write_text(
            "ETABS / OpenSees FOUNDATION REACTION REVIEW — READ FIRST\n"
            "1. The 76-ID inventory contains 32 physical supports and 44 wall mesh points. Check its selected_result_source for the actual solver scenario.\n"
            "2. Open node_audit_76/Gravity_76_Source_Support_Reactions.xlsx, Nodes 1-76.\n"
            "3. Review Critical nodes ranked for the largest ABSOLUTE Rz discrepancies.\n"
            "4. Follow the ETABS point ID map and coordinates, not identical integer IDs.\n"
            "5. Unavailable ETABS results remain blank with an explicit status.\n"
            "6. Compare wall-pier/core region totals independently; never discard node-level errors.\n"
            "7. Original source OpenSees_ID_and_Support_Audit.xlsx and generated Plotly HTML viewers are copied when present.\n"
            "8. Zoom to Node appears ONLY after rebuilding the HTML viewer with current main; old HTML will not update.\n"
            "9. 97-support CONTINUOUS_WALL_BASE_FIXED results are a sensitivity run, NOT nodewise ETABS baseline.\n"
            "10. This package alone never certifies structural equivalence.\n",
            encoding="utf-8")
        (stage/"README_UPLOAD_FIRST.txt").write_text(
            "Upload this ZIP for comparison.\n"
            "OPEN GRAVITY_VALIDATION_SCORECARD.txt FIRST for global and support reaction gates.\n"
            "Include native ETABS gravity JSON with the same load case.\n"
            "Inspect EVIDENCE_MANIFEST.json for MISSING and SKIPPED files.\n"
            "No missing physical responses are inferred.\n",encoding="utf8")
        zip_path=zip_dir/(bundle_name+".zip")
        folder_published = False
        try:
            with stage_new_report_bundle(zip_dir, (zip_path.name,)) as (_, zip_stage):
                staged_zip = zip_stage / zip_path.name
                with zipfile.ZipFile(staged_zip, "x", compression=zipfile.ZIP_DEFLATED) as archive:
                    for file in sorted(stage.rglob("*")):
                        if file.is_file():
                            archive.write(file, file.relative_to(stage.parent).as_posix())
                with zipfile.ZipFile(staged_zip) as archive:
                    invalid = archive.testzip()
                    if invalid:
                        raise OSError("Gravity ZIP failed CRC verification: " + invalid)
                if os.path.lexists(dest):
                    raise FileExistsError(f"Gravity review folder already exists: {dest}")
                stage.rename(dest)
                folder_published = True
        except (OSError, ValueError):
            if folder_published:
                dest.rename(stage)
            raise
    audit["output_folder"]=str(dest)
    audit["output_zip"]=str(zip_path)
    return audit,zip_path

def main(argv=None):
    """Run the read-only evidence bundler via CLI.

    [REF docs/source/components/gravity/comparison_bundle.py.md] CLI contract.
    """
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--export-dir",required=True)
    p.add_argument("--gravity-dir",required=True)
    p.add_argument("--output-dir",required=True)
    p.add_argument("--etabs-json")
    p.add_argument("--max-file-mb",type=float,default=40)
    a=p.parse_args(argv)
    report,archive=export_bundle(a.export_dir,a.gravity_dir,a.output_dir,
                                 etabs_json=a.etabs_json,max_file_mb=a.max_file_mb)
    print(json.dumps({"zip":str(archive),"missing":len(report["missing"]),
                      "oversize":len(report["oversize_skipped"]),
                      "comparison_verified":False},indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
