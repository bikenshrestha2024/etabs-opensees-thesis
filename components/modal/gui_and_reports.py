# -*- coding: utf-8 -*-
"""Small GUI to run the NBC 105:2025 eigen/modal-mass audit on a model script."""
from __future__ import annotations

__release__ = '134'
from OpenSees_Timing_V130 import timed_outputs
from components.shared.timing import operation_timing

import json
import os
import subprocess
import sys
import threading
from pathlib import Path


def _runtime_repo_root():
    """Actual project root under both direct imports and root exec facades.

    Root compatibility facades execute component source with __file__ still
    naming the facade. Their _component_source points to the real module.
    """
    return Path(globals().get("_component_source", __file__)).resolve().parents[2]


def _runner_source(model, output, nmodes, solver, period_inputs, mode_x, mode_y, limit_state='ULS', support_case='PHYSICAL_32', mass_policy='SOURCE_DISTRIBUTED'):
    helper_dir = str(_runtime_repo_root())
    return f'''import json, runpy, sys, traceback, os
from pathlib import Path
MODEL = Path({str(model)!r})
OUT = Path({str(output)!r})
sys.path.insert(0, str(MODEL.parent))
sys.path.insert(0, {helper_dir!r})
from components.shared.timing import operation_timing
from components.model.load_and_diaphragm_audit import (
    implementation_digest, modal_builder_digest, modal_numeric_digest)
from components.shared.file_hashing import sha256_file
try:
    if not MODEL.is_file(): raise FileNotFoundError(MODEL)
    model_data_path=MODEL.parent/'OpenSees_Complete_Model_Data_V118.json'
    config_path=MODEL.parent/'OpenSees_Complete_Model_Config_V118.json'
    before={{p: sha256_file(p) for p in (model_data_path, config_path) if p.is_file()}}
    # This script must build the final model and assign the reviewed mass.
    # Include the intended gravity preload in the same script if P-Delta effects
    # are to be present in the eigenanalysis.
    os.environ['OPENSEES_GRAVITY_PROFILE']='SEISMIC_SOURCE'
    os.environ['OPENSEES_LIMIT_STATE']={limit_state!r}
    os.environ['OPENSEES_SUPPORT_CASE']={support_case!r}
    os.environ['OPENSEES_SEISMIC_MASS_POLICY']={mass_policy!r}
    with operation_timing(OUT, 'Modal model build and gravity preload'):
        _MODEL_NAMESPACE=runpy.run_path(str(MODEL), run_name='opensees_modal_model')
        from components.model.load_case_purpose import require_seismic_build_report
        require_seismic_build_report(_MODEL_NAMESPACE.get('MODEL_REPORT'))
        from components.model.support_case_contract import require_runtime_support_case
        _SELECTED_CASE=require_runtime_support_case({support_case!r},_MODEL_NAMESPACE.get('MODEL_REPORT'))
    print('[MODAL SELECTED SUPPORT CASE VERIFIED]',_SELECTED_CASE,flush=True)
    import openseespy.opensees as ops
    from OpenSees_Modal_Analysis_NBC105_V111 import run_nbc105_modal_audit, modal_response_nodes
    story_nodes=modal_response_nodes(json.loads(model_data_path.read_text(encoding='utf-8-sig'))) if model_data_path.is_file() else []
    run_nbc105_modal_audit(ops, nmodes={int(nmodes)}, output_dir=OUT,
                           solver={str(solver)!r},
                           period_inputs={period_inputs!r},
                           fundamental_mode_x={mode_x!r}, fundamental_mode_y={mode_y!r},
                           story_nodes=story_nodes)
    after={{p: sha256_file(p) for p in (model_data_path, config_path) if p.is_file()}}
    if before != after:
        raise ValueError('Model data or configuration changed while the modal solver was running')
    target=OUT/'NBC105_Modal_V111.json'
    result=json.loads(target.read_text(encoding='utf-8-sig'))
    model_payload=json.loads(model_data_path.read_text(encoding='utf-8-sig')) if model_data_path.is_file() else {{}}
    config_payload=json.loads(config_path.read_text(encoding='utf-8-sig')) if config_path.is_file() else {{}}
    from components.modal.analysis import modal_model_basis_report
    basis=modal_model_basis_report(model_payload,config_payload,
        {limit_state!r},{period_inputs!r})
    basis['case_stiffness_basis']=_MODEL_NAMESPACE.get('MODEL_REPORT',{{}}).get(
        'stiffness_basis',basis['case_stiffness_basis'])
    result['modal_model_basis_audit']=basis
    result['selected_support_case_verification']=_SELECTED_CASE
    result['seismic_mass_policy']={mass_policy!r}
    result['gravity_profile']=os.environ['OPENSEES_GRAVITY_PROFILE']
    result['rayleigh_period_provenance']='EXTERNAL_GUI_INPUT_NOT_COMPUTED_BY_MODAL_SOLVER'
    result['limit_state']={limit_state!r}
    result['native_etabs_opensees_equivalence']='NOT_VERIFIED'
    print('[MODAL MODEL BASIS]',json.dumps(basis,sort_keys=True),flush=True)
    if model_data_path in after:
        result['model_sha256']=after[model_data_path]
    if config_path in after:
        result['model_config_sha256']=after[config_path]
    result['implementation_sha256']=implementation_digest(Path({helper_dir!r}))
    result['modal_numeric_sha256']=modal_numeric_digest(Path({helper_dir!r}))
    result['modal_builder_sha256']=modal_builder_digest(_MODEL_NAMESPACE.get('build_complete_model'))
    target.write_text(json.dumps(result,indent=2),encoding='utf-8')
except Exception as exc:
    (OUT / 'NBC105_Modal_V111_error.txt').write_text(
        str(exc) + '\\n' + traceback.format_exc(), encoding='utf-8')
    traceback.print_exc(); sys.exit(1)
'''


@timed_outputs('Modal plot and workbook export','output')
def _export_plot_and_excel(result, output, *, run_root=None):
    """Create optional Matplotlib and Excel views from the audit JSON."""
    output = Path(output)
    figures = Path(run_root) / '04_FIGURES' if run_root else output
    excel = Path(run_root) / '03_EXCEL' if run_root else output
    rows = result["rows"]
    warnings = []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        modes = [r["mode"] for r in rows]
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
        fig.suptitle(str(result.get('limit_state','Unspecified'))+' stiffness case — modal audit')
        axes[0].plot(modes, [r["period_s"] for r in rows], marker="o", color="#345995")
        pcheck = result.get("NBC_5_1_period_check")
        if pcheck:
            for axis, color in (("X", "#d1495b"), ("Y", "#00798c")):
                val = pcheck.get(f"amplified_empirical_{axis}_s")
                if val is not None:
                    axes[0].axhline(val, color=color, linestyle="--", alpha=.8, label=f"NBC amplified empirical {axis}")
                val = pcheck.get(f"rayleigh_{axis}_s")
                if val is not None:
                    axes[0].axhline(val, color=color, linestyle=":", alpha=.8, label=f"Rayleigh {axis}")
        axes[0].set(title="Computed modal periods", xlabel="Mode", ylabel="Period (s)")
        axes[0].grid(True, alpha=.3)
        if pcheck: axes[0].legend(fontsize=7)
        axes[1].plot(modes, [r["UX_cumulative_percent"] for r in rows], marker="o", label="UX", color="#d1495b")
        axes[1].plot(modes, [r["UY_cumulative_percent"] for r in rows], marker="o", label="UY", color="#00798c")
        axes[1].axhline(90.0, color="black", linestyle="--", linewidth=1, label="NBC 90% target")
        axes[1].set(title="Cumulative modal mass", xlabel="Mode", ylabel="Cumulative participation (%)", ylim=(0, 105))
        axes[1].grid(True, alpha=.3); axes[1].legend()
        fig.suptitle("NBC 105:2025 modal audit — eigen results, not response-spectrum design actions")
        fig.tight_layout()
        fig.savefig(figures / "NBC105_Modal_V111.png", dpi=300)
        fig.savefig(figures / "NBC105_Modal_V111.pdf")
        plt.close(fig)
    except Exception as exc:
        warnings.append(f"Matplotlib plot not created: {exc}")
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        wb = Workbook(); ws = wb.active; ws.title = "Modal Results"
        headers = list(rows[0].keys()) if rows else []
        ws.append(headers)
        for row in rows: ws.append([row.get(h) for h in headers])
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="244062")
        ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            letter = col[0].column_letter
            ws.column_dimensions[letter].width = min(38, max(14, max(len(str(c.value or "")) for c in col) + 2))
        summary = wb.create_sheet("NBC Summary")
        for row in [
            ("Standard", result["standard"]), ("Clauses", ", ".join(result["clauses"])),
            ("Requested modes", result["requested_modes"]), ("Returned modes", result["returned_modes"]),
            ("Cumulative UX (%)", result["cumulative_UX_percent"]), ("Cumulative UY (%)", result["cumulative_UY_percent"]),
            ("UX 90% reached", result["UX_90_percent_reached"]), ("UY 90% reached", result["UY_90_percent_reached"]),
            ("First mode reaching target", str(result["first_mode_reaching_target"])),
            ("Combination cutoff (Hz, exclusive)", result.get(
                "modal_combination_cutoff_hz_exclusive",
                result.get("minimum_modal_combination_frequency_hz"))),
            ("Modes at or above cutoff", str(result["modes_at_or_above_33_Hz"])),
            ("NBC reference", "§7.3 pp. 40–41 and §§7.4–7.5 p. 41"),
            ("Missing-mass correction", result["missing_mass_correction"]),
            ("Modal combination", result["modal_combination"]), ("Base-shear scaling", result["base_shear_scaling"]),
            ("Interpretation", "Eigen/modal-mass audit only; not a complete NBC response-spectrum analysis."),
            ("Modal mass coverage", result.get("mass_coverage_only_status","NOT_CERTIFIED")),
            ("Source foundation mapping", str(result.get("modal_model_basis_audit",{}).get("exported_restraint_point_count","UNAVAILABLE"))+" mapped source restraint IDs; 32 user-confirmed physical foundations + 44 wall mesh points"),
            ("Modal stiffness basis", result.get("modal_model_basis_audit",{}).get("case_stiffness_basis","UNAVAILABLE")),
            ("Rayleigh period provenance", "EXTERNAL GUI INPUT, NOT CALCULATED IN THIS MODAL SOLVE"),
            ("Native ETABS/OpenSees equivalence", result.get("native_etabs_opensees_equivalence","NOT_VERIFIED")),

        ]: summary.append(row)
        if pcheck:
            summary.append(("NBC 5.1 system family", pcheck.get("system_type")))
            summary.append(("NBC 5.1 height H (m)", pcheck.get("height_m")))
            for axis in ("X", "Y"):
                for label, key in (("Wall Aw (m²)", f"wall_Aw_{axis}_m2"),
                                   ("Empirical period (s)", f"empirical_{axis}_s"),
                                   ("Amplified empirical period (s)", f"amplified_empirical_{axis}_s"),
                                   ("Rayleigh period (s)", f"rayleigh_{axis}_s"),
                                   ("Adopted design period (s)", f"adopted_design_period_{axis}_s"),
                                   ("Modal/adopted ratio", f"modal_to_adopted_period_ratio_{axis}")):
                    summary.append((f"{axis} — {label}", pcheck.get(key)))
                summary.append((f"{axis} — status", pcheck.get(f"adopted_period_status_{axis}")))
        for cell in summary[1]: cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="244062")
        summary.column_dimensions["A"].width = 34; summary.column_dimensions["B"].width = 110
        wb.save(excel / "NBC105_Modal_V111.xlsx")
    except Exception as exc:
        warnings.append(f"Excel workbook not created: {exc}")
    return warnings


def prepare_canonical_modal_run(export_dir, limit_state, model_script):
    """Create a model-script-traceable, independent ULS/SLS modal case.

    The SHA here identifies the source Python script, not ETABS EDB or the
    assembled OpenSees numerical model.

    References:
        [REF docs/source/components/modal/gui_and_reports.py.md]
    """
    from components.shared.file_hashing import sha256_file
    from components.inputs.output_contract import create_case_run, atomic_json
    from components.inputs.project_workbooks import analysis_output_folder
    from components.inputs.output_layout import export_root_for
    export=export_root_for(export_dir)
    state=str(limit_state).strip().upper()
    if state not in ("ULS","SLS"):
        raise ValueError("Single ULS/SLS state required")
    model=Path(model_script).expanduser().resolve(strict=True)
    if not model.is_file() or model.suffix.casefold() != ".py":
        raise ValueError("Modal source must be an existing model-builder Python file")
    script_sha256=sha256_file(model)
    case_name=analysis_output_folder(export,state).name
    run=create_case_run(export,"MODAL",case_name,state=state,
                        source_script_sha256=script_sha256,run_layout="STATE_RUN")
    atomic_json(run/"00_INPUT_SOURCE"/"MODAL_INPUT_PROVENANCE.json",{
        "source_model_script":str(model),
        "model_script_sha256":script_sha256,
        "assembled_model_sha256":None,
        "source_edb_sha256":None,
        "limit_state":state,
        "status":"MODEL_SCRIPT_IDENTIFIED_NOT_NATIVE_ETABS_EQUIVALENCE",
    })
    return run


def bind_canonical_modal_result(run, model_script, result):
    """Bind a completed modal case to its verified source files.

    [REF docs/source/components/modal/gui_and_reports.py.md]
    """
    from hashlib import sha256
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json, inspect_case_manifest
    from components.inputs.output_layout import export_root_for
    from components.inputs.project_workbooks import _source_edb_path
    from components.shared.file_hashing import sha256_file

    run = Path(run)
    model = Path(model_script).resolve(strict=True)
    inspected = inspect_case_manifest(run, expected_stage="MODAL")
    if not inspected["valid"] or inspected["state"] != result["limit_state"]:
        raise ValueError("Modal result does not belong to the selected run")
    inputs = run / "00_INPUT_SOURCE"
    case_path = inputs / "CASE_MANIFEST.json"
    provenance_path = inputs / "MODAL_INPUT_PROVENANCE.json"
    case = json.loads(case_path.read_text(encoding="utf-8-sig"))
    provenance = json.loads(provenance_path.read_text(encoding="utf-8-sig"))
    if case["source_script_sha256"] != sha256_file(model):
        raise ValueError("Modal model script changed while the solver was running")
    data = model.with_name("OpenSees_Complete_Model_Data_V118.json")
    config = model.with_name("OpenSees_Complete_Model_Config_V118.json")
    for path, field in ((data, "model_sha256"), (config, "model_config_sha256")):
        if result.get(field) and (not path.is_file() or result[field] != sha256_file(path)):
            raise ValueError("Modal model input changed while the solver was running: " + path.name)
    result_bytes = require_unlinked_export_path(
        run / "02_RESULTS" / "NBC105_Modal_V111.json").read_bytes()
    if json.loads(result_bytes.decode("utf-8-sig")) != result:
        raise ValueError("Saved modal result changed before completion was recorded")

    edb_sha = None
    source_context = export_root_for(model.parent) / "00_SOURCE_MANIFEST" / "PROJECT_CONTEXT.json"
    if data.is_file() and result.get("model_sha256") and source_context.is_file():
        context = json.loads(source_context.read_text(encoding="utf-8-sig"))
        declared = context.get("source_edb")
        exported = _source_edb_path(model.parent)
        if declared and exported:
            edb = Path(declared).expanduser().resolve()
            if (edb == Path(exported).expanduser().resolve() and edb.suffix.lower() == '.edb'
                    and edb.is_file() and sha256_file(edb) == context.get("source_edb_sha256")):
                edb_sha = context["source_edb_sha256"]
    model_sha = result.get("model_sha256")
    case.update(model_sha256=model_sha, source_edb_sha256=edb_sha,
                model_config_sha256=result.get("model_config_sha256"),
                modal_builder_sha256=result.get("modal_builder_sha256"),
                modal_result_sha256=sha256(result_bytes).hexdigest())
    provenance.update(assembled_model_sha256=model_sha, source_edb_sha256=edb_sha,
                      model_config_sha256=result.get("model_config_sha256"),
                      modal_builder_sha256=result.get("modal_builder_sha256"))
    if model_sha:
        provenance["status"] = "SOURCE_FILES_IDENTIFIED_NOT_NATIVE_ETABS_EQUIVALENCE"
    atomic_json(provenance_path, provenance)
    atomic_json(case_path, case)


def _modal_archive_matches(target, digests, status):
    """[REF docs/source/components/modal/gui_and_reports.py.md]
    Verify the existing ZIP has exactly the current evidence before reuse.
    """
    import hashlib
    from zipfile import BadZipFile, ZipFile

    try:
        with ZipFile(target) as archive:
            names = archive.namelist()
            if len(names) != len(digests) + 1 or set(names) != {*digests, 'EVIDENCE_MANIFEST.json'}:
                return False
            metadata = json.loads(archive.read('EVIDENCE_MANIFEST.json'))
            if (metadata['schema'] != 'thesis-evidence-zip-v1'
                    or metadata['status'] != status
                    or metadata['engineering_acceptance'] != 'NOT_VERIFIED'
                    or metadata['file_count'] != len(digests)
                    or {row['archive_path']: row['sha256'] for row in metadata['files']} != digests):
                return False
            for name, digest in digests.items():
                with archive.open(name) as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                        return False
    except (OSError, KeyError, ValueError, TypeError, AttributeError, BadZipFile, RuntimeError):
        return False
    return True


def package_modal_evidence(run_folder, limit_state, *, canonical=True):
    """Archive one completed modal case; never rerun gravity or eigenanalysis.

    References:
        [REF docs/source/components/modal/gui_and_reports.py.md]
    """
    from components.shared.timing import operation_timing

    root = Path(run_folder).expanduser().absolute()
    log_root = root / '01_LOGS' if (root / '01_LOGS').is_dir() else root
    with operation_timing(log_root, 'Modal evidence ZIP', kind='export'):
        return _package_modal_evidence(root, limit_state, canonical=canonical)


def _package_modal_evidence(root, limit_state, *, canonical):
    from hashlib import sha256
    from components.inputs.evidence_archive import publish_case_evidence_zip
    from components.inputs.export_mirror import is_linked_path, require_unlinked_export_path
    from components.inputs.output_contract import (
        atomic_json, inspect_case_manifest, modal_run_requires_manifest, read_saved_modal_result)
    from components.inputs.review_zip_paths import review_zip_directory
    from components.shared.file_hashing import sha256_file

    state=str(limit_state).strip().upper()
    if state not in ('ULS','SLS'):
        raise ValueError('A single reviewed ULS or SLS state is required')
    managed = modal_run_requires_manifest(root)
    reviewed = {}
    run = None
    if managed:
        run = inspect_case_manifest(root, expected_stage='MODAL')
        if not run['valid']:
            raise ValueError('Invalid modal case manifest: ' + ', '.join(run['issues']))
        if not canonical or run['state'] != state:
            raise ValueError('Requested ZIP source or state differs from the canonical modal run')
        if run['solver_status'] != 'COMPLETED_SOLVER_ONLY':
            raise ValueError('Modal ZIP requires a COMPLETED_SOLVER_ONLY case')
        reviewed['00_INPUT_SOURCE/CASE_MANIFEST.json'] = run['manifest_sha256']
    result=(root/'02_RESULTS'/'NBC105_Modal_V111.json' if canonical
            else root/'NBC105_Modal_V111.json')
    if not result.is_file():
        raise FileNotFoundError(f'No completed modal result to package: {result}')
    result_data, result_bytes = read_saved_modal_result(result, case_manifest=run)
    if result_data.get('limit_state') and result_data['limit_state'] != state:
        raise ValueError('Requested ZIP state differs from saved modal state')
    modes = result_data.get('returned_modes')
    if type(modes) is not int or modes <= 0:
        raise ValueError('No completed eigenmodes in saved modal report')
    sections=(('00_INPUT_SOURCE','01_LOGS','02_RESULTS','03_EXCEL','04_FIGURES','06_REVIEW')
              if canonical else ('',))
    allowed={'.json','.csv','.xlsx','.txt','.log','.png','.pdf'}
    organized={'.csv':'03_EXCEL','.xlsx':'03_EXCEL','.pdf':'04_FIGURES','.png':'04_FIGURES'}
    from filecmp import cmp
    files=[]
    for section in sections:
        folder=root/section if section else root
        if not folder.is_dir():
            continue
        for source in sorted(folder.iterdir()):
            if source.is_file() and source.suffix.lower() in allowed:
                alternate=organized.get(source.suffix.lower())
                if canonical and section=='02_RESULTS' and alternate:
                    copy=root/alternate/source.name
                    if copy.is_file() and not copy.is_symlink() and cmp(source,copy,shallow=False):
                        continue
                name=f'{section}/{source.name}' if section else source.name
                files.append((name,source))
    zip_dir=review_zip_directory(root)
    stage_archive = canonical and zip_dir != root/'07_EXPORT_ZIP'
    status = 'COMPLETED_EIGEN_AUDIT_NATIVE_MODEL_EQUIVALENCE_NOT_VERIFIED'
    digests = None
    if managed:
        reviewed[result.relative_to(root).as_posix()] = sha256(result_bytes).hexdigest()
        digests = {name: sha256_file(require_unlinked_export_path(source)) for name, source in files}
        if any(digests.get(name) != digest for name, digest in reviewed.items()):
            raise ValueError('Modal completion evidence changed during collection; retry the export')
    if stage_archive:
        if root.parent.name != state:
            raise ValueError('Requested ZIP state differs from modal run folder state')
        stem = f'Modal_{state}_{root.name}'
    else:
        stem = f'NBC105_Modal_{state}_Evidence'
    revision=1
    while True:
        filename=f'{stem}_V{revision:02d}.zip' if revision>1 else stem+'.zip'
        target = zip_dir / filename
        if is_linked_path(target):
            raise ValueError(f'Refusing linked modal ZIP {target}')
        if target.exists():
            if stage_archive:
                if digests is None:
                    digests = {name: sha256_file(require_unlinked_export_path(source))
                               for name, source in files}
                if _modal_archive_matches(target, digests, status):
                    archive = target
                    break
        else:
            try:
                archive = publish_case_evidence_zip(
                    root,filename=filename,files=files,overwrite=False,
                    expected_sha256=digests,status=status)
                break
            except FileExistsError:
                continue
        revision+=1
    if stage_archive:
        stage = zip_dir.parent
        atomic_json(zip_dir/f'LATEST_MODAL_{state}.json', {
            'schema':'modal-evidence-locator-v1',
            'state':state,
            'run_id':root.name,
            'run_dir':root.relative_to(stage).as_posix(),
            'zip':archive.relative_to(stage).as_posix(),
            'zip_sha256':sha256_file(archive),
        })
    return archive


class ModalAuditGUI:
    """Tk window that runs the NBC 105:2025 modal audit in a child OpenSeesPy process.

    Purpose: collect the model-builder script, ULS/SLS state, support case
    (default PHYSICAL_32), seismic-mass policy, mode count, eigen solver and the
    optional period inputs (height, Aw X/Y, Rayleigh periods, reviewed
    fundamental modes), then run the audit, show the plot and export the evidence.

    Assumptions: Rayleigh periods typed here are external inputs; the eigen audit
    does not compute NBC 105:2025 §5.1.1 Rayleigh work sums, and its output marks
    them EXTERNAL_GUI_INPUT_NOT_COMPUTED_BY_MODAL_SOLVER. The primary support set
    is the 32 physical foundation supports; other mapped source IDs are shear-wall
    mesh points, not additional physical supports.

    References:
        [REF docs/source/components/modal/gui_and_reports.py.md]
        [REF NBC105-2025 §5.1.2, printed pp. 28–30; components/inputs/aw_sources.py resolve_aw] Aw auto-fill.

    Limitations: user-interface orchestration only. A completed run reports mass
    coverage; native ETABS/OpenSees equivalence and code acceptance stay NOT_VERIFIED.
    """
    def __init__(self, parent=None):
        global tk, ttk, filedialog, messagebox
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        self._owns_root = parent is None
        self.root = tk.Toplevel(parent) if parent is not None else tk.Tk()
        self.root.title("NBC 105:2025 — OpenSees Modal Audit")
        self.root.geometry("1120x780")
        self.root.minsize(900, 680)
        self.model = tk.StringVar()
        self.python = tk.StringVar(value=sys.executable)
        self.output = tk.StringVar(value=str(Path.cwd()))
        self._output_is_automatic=True
        self.nmodes = tk.StringVar(value="40")
        self.solver = tk.StringVar(value="PythonSparse")
        self.limit_state=tk.StringVar(value='ULS')
        self.support_case=tk.StringVar(value='PHYSICAL_32')
        self.seismic_mass_policy=tk.StringVar(value='SOURCE_DISTRIBUTED')
        self.height = tk.StringVar()
        self.period_system = tk.StringVar(value="concrete shear-wall building")
        self.project_system=tk.StringVar(value='Project structural system: load the reviewed Excel source; confirm the period formula separately.')
        self.aw_x = tk.StringVar()
        self.aw_y = tk.StringVar()
        self.tr_x = tk.StringVar()
        self.tr_y = tk.StringVar()
        # [REF NBC105-2025 §5.1.2, printed pp. 28–30] every auto-filled Aw shows its source.
        self.aw_source = tk.StringVar(value='Wall Aw source: not loaded yet')
        self.aw_resolution = None
        self.mode_x = tk.StringVar()
        self.mode_y = tk.StringVar()
        self.confirm = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Select an OpenSees model script to run the modal audit.")
        self._build()
        self.root.after_idle(self._select_initial_model)
        self.root.after_idle(lambda:self._fill_aw_from_sources(only_blank=True))
        self.model.trace_add('write',lambda *args:self._sync_project_system())
        from OpenSees_Research_UI_V123 import scrollable_form


    def _build(self):
        from OpenSees_Research_UI_V123 import scrollable_form
        outer = scrollable_form(self.root,padding=14)
        tools=ttk.Frame(outer);tools.pack(fill='x',pady=4)
        from components.ui.output_folder import add_open_output_button
        add_open_output_button(tools,self.output,window=self.root)
        ttk.Button(tools,text='View modal figure',command=self._view_plot).pack(side='left',padx=4)
        ttk.Label(outer, text="NBC 105:2025 MODAL ANALYSIS AUDIT", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(outer, text="Eigen periods + frequency + directional modal mass participation + NBC checks (§7.3–7.5)", wraplength=850, anchor="w", justify="left").pack(anchor="w", pady=(4, 12))
        form = ttk.LabelFrame(outer, text="Run inputs", padding=10); form.pack(fill="x")
        self._path_row(form, "OpenSees model script", self.model, self._pick_model)
        self._path_row(form, "Python executable with OpenSeesPy", self.python, self._pick_python)
        case_row=ttk.Frame(form);case_row.pack(fill='x',pady=4)
        ttk.Label(case_row,text="Foundation node case").pack(side='left')
        ttk.Combobox(case_row,textvariable=self.support_case,values=("PHYSICAL_32","SOURCE_76","WALL_BASE_97"),
                     state="readonly",width=19).pack(side='left',padx=8)
        ttk.Label(case_row,text="Seismic mass operator").pack(side='left',padx=(12,4))
        ttk.Combobox(case_row,textvariable=self.seismic_mass_policy,
                     values=("SOURCE_DISTRIBUTED","STORY_LUMPED_NBC"),
                     state="readonly",width=22).pack(side='left',padx=8)
        ttk.Label(form,text="32 physical foundations are primary; 76/97 are diagnostic restraints. Optional floor lumping changes dynamic mass and must be checked against source ETABS.",
                  wraplength=970).pack(anchor='w')
        self._path_row(form, "Output folder", self.output, self._pick_output)
        row = ttk.Frame(form); row.pack(fill="x", pady=4)
        ttk.Label(row, text="Requested modes").pack(side="left")
        ttk.Entry(row, textvariable=self.nmodes, width=8).pack(side="left", padx=(8, 18))
        ttk.Label(row, text="Stiffness case / eigen solver").pack(side="left")
        ttk.Combobox(row,textvariable=self.limit_state,values=('ULS','SLS','Both'),state='readonly',width=10).pack(side='left',padx=6)
        ttk.Combobox(row, textvariable=self.solver, values=("PythonSparse", "-genBandArpack", "-fullGenLapack"), state="readonly", width=22).pack(side="left", padx=8)
        ttk.Label(form,text="PythonSparse is recommended for building-scale models. Native solver fallback only occurs after the call returns or raises; a stalled native call cannot time out automatically. Dense fullGenLapack is skipped above 500 nodes.",foreground="#8a3412",wraplength=900).pack(anchor="w")
        ttk.Label(form,textvariable=self.project_system).pack(anchor='w')
        period = ttk.LabelFrame(form, text="NBC §5.1 period comparison (SI units)", padding=8); period.pack(fill="x", pady=(8, 2))
        prow = ttk.Frame(period); prow.pack(fill="x", pady=2)
        ttk.Label(prow, text="Seismic height H (m)").pack(side="left")
        ttk.Entry(prow, textvariable=self.height, width=10).pack(side="left", padx=(6, 14))
        ttk.Label(prow, text="NBC §5.1 period formula (not the Table 5-2 system factor)").pack(side="left")
        ttk.Combobox(prow, textvariable=self.period_system, values=("concrete shear-wall building", "concrete moment-resisting frame", "steel moment-resisting frame", "steel eccentrically braced frame", "other structural system"), state="readonly", width=42).pack(side="left", padx=6)
        prow2 = ttk.Frame(period); prow2.pack(fill="x", pady=2)
        ttk.Label(prow2, text="Wall Aw X (m²)").pack(side="left")
        ttk.Entry(prow2, textvariable=self.aw_x, width=10).pack(side="left", padx=(6, 14))
        ttk.Label(prow2, text="Wall Aw Y (m²)").pack(side="left")
        ttk.Entry(prow2, textvariable=self.aw_y, width=10).pack(side="left", padx=(6, 14))
        ttk.Button(prow2, text="Fill Aw from sources", command=lambda:self._fill_aw_from_sources(only_blank=False)).pack(side="left", padx=(0, 10))
        tk.Label(prow2, text="RC dual systems with shear walls: use the reviewed wall-period expression here; system factors remain separate. For wall systems, enter directional NBC §5.1.2 Aw from first-storey effective wall segments; review openings.", wraplength=360, anchor="w", justify="left").pack(side="left")
        prow3 = ttk.Frame(period); prow3.pack(fill="x", pady=2)
        ttk.Label(prow3, text="Rayleigh T X (s)").pack(side="left")
        ttk.Entry(prow3, textvariable=self.tr_x, width=10).pack(side="left", padx=(6, 14))
        ttk.Label(prow3, text="Rayleigh T Y (s)").pack(side="left")
        ttk.Entry(prow3, textvariable=self.tr_y, width=10).pack(side="left", padx=(6, 14))
        ttk.Label(prow3, text="Optional modal mode IDs reviewed as fundamental X / Y").pack(side="left")
        ttk.Entry(prow3, textvariable=self.mode_x, width=5).pack(side="left", padx=4)
        ttk.Entry(prow3, textvariable=self.mode_y, width=5).pack(side="left", padx=4)
        tk.Label(period, textvariable=self.aw_source, wraplength=850, foreground="#1f4e79", anchor="w", justify="left").pack(anchor="w", pady=(2, 0))
        tk.Label(period, text="NBC §5.1.3: amplified empirical period = 1.25 × empirical; adopted design period = the lesser of this and Rayleigh period. ETABS eigenperiod is a comparison diagnostic; it does not replace NBC's adopted period.", wraplength=850, foreground="#9a4b24", anchor="w", justify="left").pack(anchor="w", pady=(4, 0))
        tk.Label(form, text="Select a complete OpenSees model builder with the intended geometry, constraints, seismic mass and gravity state. This audit runs it in a separate process and does not retain its domain for later analyses.", wraplength=870, foreground="#9a4b24", anchor="w", justify="left").pack(anchor="w", pady=(8, 4))
        tk.Checkbutton(form, text="I reviewed the model script, mass source, constraints and gravity preload for this modal run.", variable=self.confirm, wraplength=840, anchor="w", justify="left").pack(anchor="w", pady=5)
        run_row=ttk.Frame(outer);run_row.pack(anchor="w", pady=10)
        self.run_button=ttk.Button(run_row, text="Run selected SLS / ULS modal audit", command=self._run);self.run_button.pack(side="left")
        ttk.Button(run_row,text="Export saved modal ZIP",command=self._export_saved_zip).pack(side="left",padx=5)
        add_open_output_button(run_row,lambda:self._last_result_folder or self.output.get(),window=self.root,padx=8)
        self._last_result_folder=None
        self.stop_button=ttk.Button(outer,text="Stop modal solver and skip pending states",
                                    command=self._stop_modal,state="disabled")
        self.stop_button.pack(anchor="w",pady=3)
        from OpenSees_Research_UI_V123 import copyable_log
        from components.shared.case_status import panel
        self.case_board=panel(outer)
        self.run_log=copyable_log(outer,self.status,height=6)
        box = ttk.LabelFrame(outer, text="NBC interpretation", padding=10); box.pack(fill="both", expand=True, pady=(10, 0))
        notes = (
            "• NBC 105:2025 §7.3: target at least 90% cumulative seismic mass in each horizontal direction.\n"
            "• Modal combination uses modes below 33 Hz; effects of modes at/above 33 Hz require missing-mass correction.\n"
            "• Inspect mode shapes and classify modes belonging to the horizontal load-resisting system.\n"
            "• Apply CQC/SRSS and closely-spaced-mode provisions under §7.4; compare MRSM and ESM base shear and apply §7.5 scaling when required.\n\n"
            "This audit computes eigen/modal-mass results and flags required follow-up. It does not calculate response-spectrum member forces, missing-mass correction, modal combination, or base-shear scaling."
        )
        tk.Label(box, text=notes, justify="left", wraplength=850, anchor="nw").pack(anchor="nw")

    def _fill_aw_from_sources(self, only_blank=True):
        """Fill blank Aw from the ETABS-linked Excel method or OpenSees geometry.

        Runs in a worker thread; values that the workbook import already set
        are kept unless the user presses the button (only_blank=False).

        References:
            [REF NBC105-2025 §5.1.2, printed pp. 28–30; components/inputs/aw_sources.py resolve_aw]
        """
        model=self.model.get().strip()
        if not model:
            self.aw_source.set('Wall Aw source: select the OpenSees model script first.');return
        if only_blank and self.aw_x.get().strip() and self.aw_y.get().strip():
            self.aw_source.set('Wall Aw source: source-verified project workbook (loaded at start-up).');return
        export=Path(model).parent;state=self.limit_state.get()
        self.aw_source.set('Wall Aw source: searching ETABS-linked Excel method and OpenSees geometry…')
        def work():
            try:
                from components.inputs.aw_sources import resolve_aw
                res=resolve_aw(export,state)
            except Exception as exc:
                self.root.after(0,lambda e=str(exc):self.aw_source.set('Wall Aw source: lookup failed: '+e));return
            def apply():
                self.aw_resolution={k:v for k,v in res.items() if k!='reference'}
                parts=[]
                for axis,var in (('X',self.aw_x),('Y',self.aw_y)):
                    value=res.get(axis)
                    if value is not None and (not only_blank or not var.get().strip()):
                        var.set(f'{value:.10g}')
                    parts.append(f"{axis}: {res['labels'].get(axis,'not filled')}")
                notes=[n for n in res.get('notes',[]) if n]
                self.aw_source.set('Wall Aw source — '+' | '.join(parts)
                    +((' | ' + notes[0]) if notes and res.get('method')!='ORIGINAL_EXCEL_METHOD_ETABS_LINKED' else ''))
            self.root.after(0,apply)
        __import__('threading').Thread(target=work,daemon=True).start()

    def _sync_project_system(self):
        try:
            from OpenSees_Project_Inputs_V123 import import_project_inputs
            from components.nbc105.clause_05_dynamic_characteristics import (
                RC_DUAL_SHEAR_WALL_ROW, RC_DUAL_SHEAR_WALL_SOURCE)
            state='SLS' if self.limit_state.get()=='SLS' else 'ULS'
            data=import_project_inputs(_runtime_repo_root(),Path(self.model.get()).parent,state,
                                       structural_system_row=RC_DUAL_SHEAR_WALL_ROW)
            workbook_system=str(data['values'].get('system_excel','')).strip()
            self.period_system.set('concrete shear-wall building')
            note='Project: RC shear-wall dual system, '+RC_DUAL_SHEAR_WALL_SOURCE
            if workbook_system:
                note+=' | Workbook system label: '+workbook_system
            self.project_system.set(note)
        except Exception as exc:
            self.project_system.set('Structural-system import unavailable: '+str(exc))

    def _path_row(self, parent, label, var, command):
        row = ttk.Frame(parent); row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, width=31).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(row, text="Browse…", command=command).pack(side="left")

    def _select_initial_model(self):
        if not self.model.get():
            from OpenSees_Complete_Export_V118 import autoselect_inputs
            autoselect_inputs(self,r'D:/Thesis Opensees/Etabs Nodes Export','modal_model_script')
        self._route_automatic_output()

    def _route_automatic_output(self):
        if self._output_is_automatic and self.model.get():
            from components.inputs.output_layout import export_root_for
            self.output.set(str(export_root_for(Path(self.model.get()).parent)/'04_MODAL'))

    def _pick_model(self):
        p = filedialog.askopenfilename(parent=self.root, filetypes=[("Python scripts", "*.py"), ("All files", "*.*")])
        if p:
            self.model.set(p)
            self._route_automatic_output()

    def _view_plot(self):
        from OpenSees_Results_UI_V127 import modal_results
        try:modal_results(self.root,self._last_result_folder or self.output.get())
        except Exception as exc:messagebox.showerror('Modal results',str(exc),parent=self.root)

    def _export_saved_zip(self):
        """Package an earlier completed case without re-running the modal solver."""
        from components.inputs.output_contract import modal_run_requires_manifest

        chosen=filedialog.askdirectory(parent=self.root,
            title="Select completed modal run or its 02_RESULTS folder",
            initialdir=self._last_result_folder or self.output.get())
        if not chosen:
            return
        try:
            root=Path(chosen).expanduser()
            if root.name in ('00_INPUT_SOURCE','01_LOGS','02_RESULTS','03_EXCEL',
                             '04_FIGURES','06_REVIEW','07_EXPORT_ZIP'):
                root=root.parent
            canonical=(modal_run_requires_manifest(root)
                       or (root/'00_INPUT_SOURCE'/'CASE_MANIFEST.json').is_file())
            result=(root/'02_RESULTS'/'NBC105_Modal_V111.json' if canonical
                    else root/'NBC105_Modal_V111.json')
            data=json.loads(result.read_text(encoding='utf-8-sig'))
            state=str(data.get('limit_state') or '').upper()
            if not state and canonical:
                case=json.loads((root/'00_INPUT_SOURCE'/'CASE_MANIFEST.json').read_text(encoding='utf-8-sig'))
                state=str(case.get('state') or '').upper()
            archive=package_modal_evidence(root,state,canonical=canonical)
            messagebox.showinfo('Modal evidence ZIP created',
                f'ZIP: {archive}\n\nThe saved solver results were not rerun. '
                'This archive is review evidence only; native ETABS equivalence remains NOT VERIFIED.',
                parent=self.root)
        except Exception as exc:
            messagebox.showerror('Modal ZIP export failed',str(exc),parent=self.root)

    def _pick_python(self):
        p = filedialog.askopenfilename(parent=self.root, filetypes=[("Python", "python.exe"), ("All files", "*.*")])
        if p: self.python.set(p)

    def _pick_output(self):
        p = filedialog.askdirectory(parent=self.root)
        if p:self._output_is_automatic=False;self.output.set(p)

    def _stop_modal(self):
        """User-requested subprocess cancellation; no modal acceptance."""
        self.case_board["cancelled"]=True
        process=self.case_board.get("process")
        if process is not None and process.poll() is None:
            try:process.terminate()
            except OSError as exc:
                self.status.set("Modal cancellation request failed: "+str(exc))
        self.status.set("Modal cancel requested; no partial files constitute a PASS.")
        self.stop_button.configure(state="disabled")

    def _run(self):
        try:
            model = Path(self.model.get()).expanduser().resolve()
            python = Path(self.python.get()).expanduser().resolve()
            output = Path(self.output.get()).expanduser().resolve()
            n = int(self.nmodes.get())
            if not model.is_file(): raise ValueError("Select an existing model script.")
            if not python.is_file(): raise ValueError("Select the Python executable that has OpenSeesPy installed.")
            if n < 1: raise ValueError("Requested mode count must be positive.")
            if not self.confirm.get(): raise ValueError("Review the model inputs and check the acknowledgement before running.")
            output.mkdir(parents=True, exist_ok=True)
            period_inputs = None
            if self.height.get().strip():
                period_inputs = {"height_m": float(self.height.get()), "system_type": self.period_system.get()}
                if self.period_system.get() == "concrete shear-wall building":
                    period_inputs["wall_aw_x_m2"] = float(self.aw_x.get()) if self.aw_x.get().strip() else None
                    period_inputs["wall_aw_y_m2"] = float(self.aw_y.get()) if self.aw_y.get().strip() else None
                period_inputs["rayleigh_x_s"] = float(self.tr_x.get()) if self.tr_x.get().strip() else None
                period_inputs["rayleigh_y_s"] = float(self.tr_y.get()) if self.tr_y.get().strip() else None
            mode_x = int(self.mode_x.get()) if self.mode_x.get().strip() else None
            mode_y = int(self.mode_y.get()) if self.mode_y.get().strip() else None
            from components.model.support_case_contract import normalize_support_case
            chosen_case=normalize_support_case(self.support_case.get())
            chosen_mass=self.seismic_mass_policy.get()
        except Exception as exc:
            messagebox.showerror("Modal audit inputs", str(exc), parent=self.root); return
        states=('ULS','SLS') if self.limit_state.get()=='Both' else (self.limit_state.get(),)
        from components.inputs.project_workbooks import analysis_output_folder
        from components.inputs.output_contract import record_case_status
        from components.inputs.output_layout import export_root_for
        from components.shared.case_status import CaseLedger
        ledger_root=(export_root_for(model.parent)/"04_MODAL"/"00_BATCH_STATUS"
                     if self._output_is_automatic else output)
        ledger_root.mkdir(parents=True,exist_ok=True)
        ledger=CaseLedger(ledger_root/"Modal_Batch_Status_V151.json",states)
        self.case_board["ledger"]=ledger;self.case_board["cancelled"]=False
        base_output=output
        solver=self.solver.get()
        self.run_button.configure(state='disabled')
        self.stop_button.configure(state='normal')
        def worker():
            messages=[]
            try:
                for state in states:
                    if self.case_board.get("cancelled"):break
                    ledger.set(state,"RUNNING","Stage 1/3: model and gravity preload")
                    run_root=None
                    if self._output_is_automatic:
                        run_root=prepare_canonical_modal_run(model.parent,state,model)
                        state_output=run_root/"02_RESULTS"
                        output=state_output
                        record_case_status(run_root,"RUNNING")
                    else:
                        state_output=base_output
                        output=state_output/("Modal_"+state)
                    output.mkdir(parents=True,exist_ok=True)
                    self._last_result_folder=str(run_root or output)
                    # [REF NBC105-2025 §5.1.2, printed pp. 28–30] keep the Aw provenance beside the result.
                    (output/'Wall_Aw_Source.json').write_text(json.dumps(dict(
                        wall_aw_x_m2=(period_inputs or {}).get('wall_aw_x_m2'),
                        wall_aw_y_m2=(period_inputs or {}).get('wall_aw_y_m2'),
                        label=self.aw_source.get(),
                        resolution=self.aw_resolution,
                        code_accepted=False),indent=2,default=str),encoding='utf-8')
                    self.root.after(0,lambda state=state,output=output:self.status.set(f'Running {state} stiffness case: stage 1/3: rebuild + gravity preload; stage 2/3: solve {n} modes with {solver}; stage 3/3: mass participation, period comparison and export. Results: {output}'))
                    source=_runner_source(model,output,n,solver,period_inputs,mode_x,mode_y,state,chosen_case,chosen_mass)
                    runner=(run_root/"00_INPUT_SOURCE" if run_root else output)/'_run_nbc105_modal_v111.py'
                    runner.write_text(source,encoding='utf-8')
                    log = (run_root/"01_LOGS" if run_root else output) / "NBC105_Modal_V111_run.log"
                    with operation_timing(output, f"Modal {state} solver process") as elapsed:
                        proc = subprocess.Popen([str(python), '-u', str(runner)], cwd=str(model.parent), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env={**dict(__import__('os').environ),'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1'})
                        self.case_board["process"]=proc
                        with log.open('w',encoding='utf-8') as stream:
                            for line in proc.stdout:
                                stream.write(line);stream.flush()
                                if "[GRAVITY] PASS" in line:
                                    stage="Stage 2/3: eigenanalysis"
                                    if solver!='PythonSparse':stage+='; native solver has no timeout, stop and rerun with PythonSparse if stalled'
                                    ledger.set(state,"RUNNING",stage)
                                if "[NBC105 MODAL]" in line:ledger.set(state,"RUNNING","Stage 3/3: reports and mass participation")
                                self.root.after(0,lambda text=line:self.status.set(text.rstrip()))
                        proc.wait()
                        from components.shared.case_status import modal_exit_status
                        exit_state=modal_exit_status(
                            self.case_board.get("cancelled",False),proc.returncode)
                        if exit_state != "COMPLETED":
                            elapsed.finish(exit_state.lower(), error=f"Solver exit {proc.returncode}; see {log.name}")
                    if exit_state=="CANCELLED":
                        msg=(f"Operator cancelled {state}; solver process stopped. "
                             f"Partial files in {output} must NOT be treated as modal PASS.")
                        ledger.set(state,"CANCELLED",msg)
                        if run_root:record_case_status(run_root,"INTERRUPTED",message=msg)
                        messages.append(msg)
                        break
                    if proc.returncode:
                        msg = f"Run failed (exit {proc.returncode}). See {log}"
                        if run_root:record_case_status(run_root,"FAILED",message=msg)
                    else:
                        result = json.loads((output / "NBC105_Modal_V111.json").read_text(encoding="utf-8"))
                        result['limit_state']=state
                        (output/'NBC105_Modal_V111.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
                        export_warnings = _export_plot_and_excel(result, output, run_root=run_root)
                        if run_root:
                            bind_canonical_modal_result(run_root, model, result)
                            record_case_status(run_root,"COMPLETED_SOLVER_ONLY",
                                message="Eigenanalysis completed; physical equivalence unverified.")
                        else:
                            import shutil
                            shutil.copy2(output/'NBC105_Modal_V111.json',state_output/f'NBC105_Modal_{state}_V127.json')
                            shutil.copy2(output/'NBC105_Modal_V111.json',state_output/'NBC105_Modal_V111.json')
                        # ZIP is a separate evidence-publication gate; do not silently call it success.
                        evidence_zip=None
                        try:
                            evidence_zip=package_modal_evidence(
                                run_root or output,state,canonical=bool(run_root))
                        except Exception as exc:
                            export_warnings.append("Modal evidence ZIP FAILED: "+str(exc))
                        msg = (f"Finished {state}: {len(result.get('rows',[]))} eigenmodes. UX cumulative={result['cumulative_UX_percent']:.3f}%; UY cumulative={result['cumulative_UY_percent']:.3f}%. Modal mass coverage is not a section design PASS. "
                               f"Review CSV/JSON/TXT outputs and log in {output}.")
                        if evidence_zip:
                            msg += f" Evidence ZIP: {evidence_zip}."
                        if export_warnings:
                            msg += "\n" + "\n".join(export_warnings)
                    ledger.set(state,exit_state,msg)
                    messages.append(msg)
                summary='\n'.join(messages)
                self.root.after(0,lambda summary=summary:self.status.set(summary))
                from components.ui.output_folder import offer_open_folder
                folder=self._last_result_folder or str(base_output)
                self.root.after(0,lambda summary=summary,folder=folder:offer_open_folder(
                    folder,summary,parent=self.root,title='Modal audit batch finished'))
            except Exception as exc:
                error_text=str(exc)
                if 'run_root' in locals() and run_root:
                    try:
                        record_case_status(run_root,"FAILED",message=error_text)
                    except (OSError,ValueError):
                        pass
                self.root.after(0,lambda error_text=error_text:self.status.set('Error: '+error_text))
            finally:
                self.case_board["process"]=None
                ledger.finish_pending("Batch interrupted or cancelled; inspect log")
                self.root.after(0,lambda:self.run_button.configure(state='normal'))
                self.root.after(0,lambda:self.stop_button.configure(state='disabled'))
        threading.Thread(target=worker, daemon=True).start()

    def run(self):
        if self._owns_root:
            self.root.mainloop()


if __name__ == "__main__":
    ModalAuditGUI().run()
