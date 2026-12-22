# -*- coding: utf-8 -*-
"""V110 gravity runner: incremental static loading, equilibrium, freeze, forces and reports."""
from __future__ import annotations

__release__ = '134'
# REVIEW NOTES: This GUI reads literal GRAVITY_GUI_INPUTS metadata; it does not
# prove that the model contains every gravity source. See CODE_GUIDE_V108.md.
# OpenSees behavior references: reactions() must be called before nodeReaction();
# loadConst() freezes only patterns already present at the time of that call.
# https://openseespydoc.readthedocs.io/en/latest/src/loadConst.html
import ast
from OpenSees_Timing_V130 import timed_outputs
from components.shared.timing import operation_timing
import json
import os
import subprocess
import sys
import threading
import traceback
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

AUTO_RESULT_BASIS = "Automatic: prefer verified wall edge"
BUILDER_RESULT_BASIS = "Selected model builder"
WALL_EDGE_RESULT_BASES = {f"Verified wall edge MESH_{size:02}": size for size in (4, 8, 16)}


def _runtime_repo_root():
    """Repository/runtime root in both direct-module and exec facade contexts.

    Root-level compatibility facades set _component_source to the actual
    components/<package>/<module>.py. __file__ alone then names the facade
    and its parents[2] would point outside the active project.
    """
    from components.shared.repository_paths import runtime_repo_root
    return runtime_repo_root(__file__, globals().get("_component_source"))


from components.gravity.runner_source import runner_source as _runner_source  # tk-free; shared with direct_opensees


class GravityAnalysisGUI:
    """Tk window that runs the OpenSeesPy gravity analysis and exports its evidence.

    Purpose: select a generated model script, read its support tags and applied
    load total, run the gravity solve with the selected Python interpreter, and
    produce plots, Excel workbooks and optional comparisons with a saved ETABS
    gravity case.

    Assumptions: the default gravity profile is GRAVITY_1.0D_1.0L, in which all
    assigned dead, live and roof live loads use factor 1.0. That is a different
    load purpose from the seismic preload and from NBC 105:2025 §5.2 Table 5-1
    seismic weight, which is never a gravity factor. The primary support set is
    the 32 physical foundation supports; the 44 additional mapped source points
    belong to the shear-wall mesh and are not physical supports.

    References:
        [REF docs/source/components/gravity/gui_and_reports.py.md]
        [REF engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md]

    Limitations: orchestration only. A finished solve or a balanced total
    reaction is not engineering acceptance, per-joint ETABS equivalence or
    validation of native mesh load transfer.
    """
    def __init__(self, parent=None):
        self.win = tk.Toplevel(parent) if parent is not None else tk.Tk()
        self.win.title("OpenSeesPy — Gravity Analysis, Plots + Excel")
        self.win.geometry("1120x780")
        self.win.minsize(920, 650)
        self.model_var = tk.StringVar()
        # No cwd-derived analysis results: source model owns the project root.
        self.output_var = tk.StringVar(value="")
        self._output_is_automatic = True
        self.comparison_output_var = tk.StringVar(value="")
        self.etabs_gravity_json_var = tk.StringVar(value="")
        self.etabs_full_table_var=tk.StringVar(value="")
        self.etabs_native_assignment_var=tk.StringVar(value="")
        self.etabs_beam_forces_paths=[]
        self.etabs_analysis_paths=[]
        self.etabs_lots_var = tk.StringVar(value="No analysis lots selected.")
        self._analysis_lots_busy = False
        self.etabs_case_var = tk.StringVar(value="1. DL + LL")
        self.allow_alternate_edb = tk.BooleanVar(value=False)
        self.launch_etabs_for_gravity = tk.BooleanVar(value=True)
        self.run_missing_etabs_results = tk.BooleanVar(value=True)
        self.etabs_edb_path = tk.StringVar(value="")
        self.etabs_exe_path = tk.StringVar(value="")
        self.python_var = tk.StringVar(value=sys.executable)
        self.support_var = tk.StringVar()
        from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32
        self.reaction_support_var = tk.StringVar(value=", ".join(map(str, sorted(PROJECT_PRIMARY_32))))
        self.position_support_var = tk.StringVar()
        self.reaction_support_verification_var = tk.StringVar(
            value="32 physical foundation tags; 44 shear-wall mesh points in original source require native transfer verification")
        self.load_var = tk.StringVar()
        self.solved_reaction_var = tk.StringVar(value="Checking saved case…")
        self.solved_reaction_status_var = tk.StringVar(
            value="Select model and result folder to verify 32/76/97 saved case")
        self.steps_var = tk.StringVar(value="10")
        # Full independent gravity: all assigned dead, live AND roof live at 1.0.
        # Seismic workflows remain on AS_CONFIGURED with independent mass_factors.
        self.gravity_profile_var = tk.StringVar(value="GRAVITY_1.0D_1.0L")
        self.wall_support_strategy_var=tk.StringVar(value="32 physical foundation supports (primary)")
        self.saved_result_basis_var = tk.StringVar(value=AUTO_RESULT_BASIS)
        self.coverage_confirmed = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Select a generated model, then read the support tags and load total from its code.")
        self.gravity_operation_state=tk.StringVar(value="IDLE | No gravity solver or exporter running")
        self._gravity_busy=False
        self._build()
        # User's requested 32-point object-level comparison is the default
        # ONLY in this gravity diagnostic GUI. It releases 44 source-export
        # restraints and is NOT the native ETABS analysis-mesh equivalent.
        # All modal/MRSM/TH production runs independently retain the exact
        # 76-source-restraint baseline until native constraint equivalence is
        # established. Preserve old case-registry and run identifiers.
        self.wall_support_strategy_var.set("32 physical foundation supports (primary)")
        self.wall_support_strategy_var.trace_add(
            "write", lambda *_: self._read_code_inputs(show_error=False)
            if self.model_var.get() else self._refresh_case_reaction())
        self.wall_support_strategy_var.trace_add(
            "write", lambda *_: self.gravity_plot_identity.set(
                "SELECTION CHANGED — plots below may belong to a PREVIOUS setup. "
                "Click Load selected setup plots before interpreting any figure."))
        self.saved_result_basis_var.trace_add("write", self._changed_saved_result_basis)
        self.output_var.trace_add("write", self._changed_saved_result_basis)
        self.model_var.trace_add("write", self._changed_saved_result_basis)
        self.model_var.trace_add("write", lambda *_: self._populate_registered_sources())
        self.model_var.trace_add("write", lambda *_: self._update_auto_gravity_output())
        def populate_saved():
            from OpenSees_Complete_Export_V118 import autoselect_inputs
            if not self.model_var.get():
                autoselect_inputs(self,Path(r'D:/Thesis Opensees/Etabs Nodes Export'),'gravity_model_script')
        self.win.after_idle(populate_saved)

    def _update_auto_gravity_output(self):
        """Bind auto-selected source builder to its ONE source-owned gravity root.

        Without this callback auto-detected models leave output_var empty until
        clicking Run; previews/exports may then resolve the process CWD.
        Explicit external custom output selections are never overwritten.

        References:
            [REF docs/source/components/gravity/gui_and_reports.py.md]
        """
        if not self._output_is_automatic:
            return
        raw=self.model_var.get().strip()
        if not raw:
            self.output_var.set("")
            return
        model=Path(raw).expanduser()
        if not model.is_file():
            self.output_var.set("")
            return
        from components.gravity.output_ownership import model_workspace
        destination=model_workspace(model)
        if self.output_var.get()!=str(destination):
            self.output_var.set(str(destination))

    def _populate_registered_sources(self):
        """Source selection must never invoke a missing-Git-LFS modal dialog.

        Only verified staged copies or available registered real XLSX files are
        autofilled. Missing optional evidence does not block OpenSees gravity.
        """
        from components.inputs.project_workbooks import registered_project_source
        from components.inputs.gravity_evidence_stage import staged_gravity_workbooks
        if not self.model_var.get():
            return
        folder = Path(self.model_var.get()).parent
        try:
            from components.inputs.output_layout import export_root_for
            original = export_root_for(folder)
            previous = getattr(self,"_registered_source_owner",None)
            if previous is not None and previous != original:
                self.etabs_full_table_var.set("")
                self.etabs_native_assignment_var.set("")
                self.etabs_beam_forces_paths=[]
                self.etabs_analysis_paths=[]
                self._show_analysis_lots()
            self._registered_source_owner=original
            # Rebuilds share the original export's private source evidence.
            staged = staged_gravity_workbooks(original)
            for role, variable in (("etabs_full_table", self.etabs_full_table_var),
                                   ("etabs_assignment", self.etabs_native_assignment_var)):
                if not variable.get() and not (role == "etabs_full_table" and self.etabs_analysis_paths):
                    value = staged.get(role)
                    if not value:
                        value = registered_project_source(folder, role, missing_lfs='skip')
                    if value:
                        variable.set(value)
        except (OSError, ValueError, KeyError) as exc:
            self.status_var.set('Optional ETABS workbook evidence needs review: '+str(exc))

    def _choose_etabs_full_table(self):
        """Pick an analysed full table, Joint Reactions CSV or several analysis lots."""
        try:
            from components.inputs.etabs_excel_selection import select_analysis_lots
            selected=filedialog.askopenfilenames(
                parent=self.win,
                title="Choose analyzed ETABS Analysis Export (one file, or Ctrl/Shift "
                      "select several lots; NOT Beam Forces Element)",
                filetypes=[("ETABS analyzed Excel / Joint Reactions CSV",
                            "*.xlsx *.xlsm *.csv")])
            if selected:
                chosen=select_analysis_lots(selected)
                self.etabs_full_table_var.set(str(chosen["analysis"]))
                self.etabs_analysis_paths=list(chosen["analysis_files"])
                self._show_analysis_lots()
                if len(chosen["analysis_files"])>1:
                    self.status_var.set(
                        f"Analysis lots selected: {len(chosen['analysis_files'])}; "
                        f"Joint Reactions owner: {chosen['analysis'].name}.")
                else:
                    self.status_var.set(
                        f"Single analysis file selected: {chosen['analysis'].name}.")
        except Exception as exc:
            messagebox.showerror("Wrong ETABS source role",str(exc),parent=self.win)

    def _show_analysis_lots(self):
        if not self.etabs_analysis_paths:
            self.etabs_lots_var.set("No analysis lots selected.")
            return
        owner = self.etabs_full_table_var.get()
        names = ", ".join(path.name for path in self.etabs_analysis_paths)
        reaction_lot = Path(owner).name if owner else "pending"
        self.etabs_lots_var.set(
            f"{len(self.etabs_analysis_paths)} analysis workbook(s) | Joint Reactions: {reaction_lot}\n{names}")

    def _clear_analysis_lots(self):
        if self.etabs_full_table_var.get() in {str(path) for path in self.etabs_analysis_paths}:
            self.etabs_full_table_var.set("")
        self.etabs_analysis_paths = []
        self._show_analysis_lots()

    def _add_analysis_lots(self):
        """Add original ETABS workbooks incrementally while resolving the reaction worksheet."""
        if self._analysis_lots_busy:
            return
        selected = filedialog.askopenfilenames(
            parent=self.win, title="Add ETABS analysis Excel lots",
            filetypes=[("ETABS Excel workbooks", "*.xlsx *.xlsm")])
        if not selected:
            return
        from queue import Empty, SimpleQueue
        from components.inputs.etabs_excel_selection import select_analysis_lots

        original = tuple(self.etabs_analysis_paths)
        owner = self.etabs_full_table_var.get()
        model = self.model_var.get()
        results = SimpleQueue()
        self._analysis_lots_busy = True
        self.status_var.set("Checking selected Excel files for worksheet ownership…")

        def work():
            try:
                results.put((select_analysis_lots((*original, *selected), allow_partial=True), None))
            except Exception as exc:
                results.put((None, str(exc)))

        def poll():
            try:
                choice, error = results.get_nowait()
            except Empty:
                self.win.after(100, poll)
                return
            self._analysis_lots_busy = False
            if (original != tuple(self.etabs_analysis_paths)
                    or owner != self.etabs_full_table_var.get() or model != self.model_var.get()):
                return
            if error:
                self.status_var.set("Excel lot selection needs review. Review the worksheet owners.")
                messagebox.showerror("ETABS analysis lots", error, parent=self.win)
                return
            self.etabs_analysis_paths = choice["analysis_files"]
            self.etabs_full_table_var.set(str(choice["analysis"] or ""))
            self._show_analysis_lots()
            self.status_var.set("Analysis workbook selection updated.")

        threading.Thread(target=work, daemon=True).start()
        self.win.after(100, poll)

    def _choose_all_etabs_excel_sources(self):
        """One multiselect picker for analysis, assignment, and ALL beam parts."""
        try:
            from components.inputs.etabs_excel_selection import (
                classify_etabs_excel_selection)
            selected=filedialog.askopenfilenames(
                parent=self.win,
                title="Ctrl/Shift select analysis lot(s) + Assignment Export "
                      "+ ALL Beam Forces Element 1/2/3",
                filetypes=[("ETABS Excel exports","*.xlsx *.xlsm")])
            if not selected:
                return
            grouped=classify_etabs_excel_selection(selected, split_analysis=True)
            if grouped["analysis"] is None:
                raise ValueError(
                    "No analyzed Analysis Export selected; Ctrl+click it and "
                    "ALL beam-force parts together.")
            if not grouped["beam"]:
                raise ValueError(
                    "No Beam Forces Element parts selected; Ctrl+click all parts.")
            from components.inputs.etabs_excel_selection import validate_full_table_selection
            validate_full_table_selection(grouped["analysis"])
            self.etabs_full_table_var.set(str(grouped["analysis"]))
            if grouped["assignment"] is not None:
                self.etabs_native_assignment_var.set(str(grouped["assignment"]))
            self.etabs_beam_forces_paths=list(grouped["beam"])
            self.etabs_analysis_paths=list(grouped["analysis_files"])
            self._show_analysis_lots()
            names=", ".join(path.name for path in grouped["beam"])
            self.status_var.set(
                f"Sources selected: {len(grouped['analysis_files'])} analysis Excel files + "
                f"{int(grouped['assignment'] is not None)} assignment + "
                f"{len(grouped['beam'])} beam-force files: {names}. "
                "Each file may contain multiple sheets.")
            messagebox.showinfo(
                "ETABS Excel sources selected",
                f"Joint Reactions owner: {grouped['analysis'].name}\\n"
                f"Analysis lots selected: {len(grouped['analysis_files'])}\\n"
                f"Assignment: {grouped['assignment'].name if grouped['assignment'] else 'not selected'}\\n"
                f"Beam parts ({len(grouped['beam'])}):\\n"+
                "\\n".join(path.name for path in grouped["beam"])+
                "\\n\\nUse Build combined reference to import every selected analysis and beam lot.",
                parent=self.win)
        except Exception as exc:
            messagebox.showerror("ETABS multi-file selection",str(exc),parent=self.win)

    def _discover_etabs_beam_parts_folder(self):
        """Pick one directory; require confirmation of every numbered part."""
        try:
            from components.inputs.etabs_excel_selection import (
                discover_beam_force_parts)
            folder=filedialog.askdirectory(
                parent=self.win,
                title="Folder containing Beam Forces Element 1/2/3 XLSX exports")
            if not folder:
                return
            paths=discover_beam_force_parts(folder)
            if not messagebox.askyesno(
                    "Confirm ETABS beam-force parts",
                    f"Found {len(paths)} numbered beam-force files:\\n"+
                    "\\n".join(p.name for p in paths)+
                    "\\n\\nUse ALL of these as the original ETABS beam-source parts?",
                    parent=self.win):
                return
            self.etabs_beam_forces_paths=paths
            self.status_var.set(
                f"Found all numbered beam-force Excel parts ({len(paths)}): "+
                ", ".join(p.name for p in paths)+
                ". Ready for source validation and consolidation.")
        except Exception as exc:
            messagebox.showerror(
                "ETABS beam-force folder discovery",str(exc),parent=self.win)

    def _select_all_etabs_beam_force_workbooks(self):
        """Select all exported beam-force Excel parts, without changing model state."""
        try:
            paths=filedialog.askopenfilenames(
                parent=self.win,
                title="Select ALL ETABS Element Forces - Beams workbooks (Ctrl/Shift multi-select)",
                filetypes=[("ETABS beam-force workbooks","*.xlsx *.xlsm")])
            if not paths:
                return
            chosen=[Path(p).expanduser().resolve() for p in paths]
            if len(set(chosen)) != len(chosen):
                raise ValueError("Duplicate beam-force file selected")
            self.etabs_beam_forces_paths=chosen
            self.status_var.set(
                f"Selected {len(chosen)} ETABS beam-force Excel parts: "+
                ", ".join(path.name for path in chosen)+". "
                "Click Validate + register + consolidate; no reactions altered.")
        except Exception as exc:
            messagebox.showerror("ETABS beam-force selection",str(exc),parent=self.win)

    def _audit_all_etabs_beam_force_workbooks(self):
        """Source-bound registration and station consolidation; no solver mutation."""
        try:
            if not self.model_var.get():
                raise ValueError("Select a current exported OpenSees model first")
            if not self.etabs_beam_forces_paths:
                raise ValueError("Select all ETABS beam-force Excel parts first")
            full=self.etabs_full_table_var.get().strip()
            if not full or Path(full).suffix.lower() not in (".xlsx",".xlsm"):
                raise ValueError("Select current analyzed ETABS Analysis Export XLSX first")
            from components.inputs.etabs_excel_selection import validate_full_table_selection
            validate_full_table_selection(full)
            from components.inputs.output_layout import export_root_for
            from components.inputs.etabs_table_bundle import register_current_etabs_tables
            from components.validation.etabs_split_beam_forces import consolidate
            source_root=export_root_for(Path(self.model_var.get()).resolve().parent)
            # All newly published evidence follows the shared immutable
            # stage/state/case/run-id contract, including SOURCE_ONLY imports.
            # Old 03_BEAM_FORCES folders remain available as historical evidence.
            from components.inputs.output_contract import (
                create_case_run, record_case_status)
            from components.inputs.project_workbooks import _source_edb_path
            from components.inputs.etabs_table_bundle import _sha
            edb_path=_source_edb_path(source_root)
            if not edb_path or not Path(edb_path).is_file():
                raise FileNotFoundError(
                    "Exact source ETABS EDB is unavailable; rebuild source export first")
            case = self.etabs_case_var.get().strip()
            if not case:
                raise ValueError("Select the exact ETABS gravity output case")
            if not messagebox.askyesno("Select exact gravity case",
                    f"Extract only the literal case {case!r} from all selected beam exports?\n"
                    "Other cases stay in the original files and all-case reference. No reactions are changed.",
                    parent=self.win):
                return
            edb_digest=_sha(edb_path)
            stage=create_case_run(source_root,"ETABS_EXPORT","BEAM_FORCES",
                                  state="SOURCE_ONLY",units="kN-m-s",
                                  source_edb_sha256=edb_digest)
            try:
                summary=consolidate(self.etabs_beam_forces_paths,
                                    stage/"02_RESULTS",
                                    case=case, select_exact_case=True)
                native=self.etabs_native_assignment_var.get().strip()
                manifest,registry=register_current_etabs_tables(
                    source_root,full,self.etabs_beam_forces_paths,
                    assignment=(native if native and Path(native).suffix.lower()
                                in (".xlsx",".xlsm") else None))
                if registry["source_edb_sha256"] != edb_digest:
                    raise ValueError("Source EDB changed during beam-force registration")
            except Exception:
                record_case_status(stage,"FAILED",
                    message="SOURCE_ONLY ETABS beam evidence failed to validate or register")
                raise
            record_case_status(stage,"INCOMPLETE",
                message="SOURCE_ONLY: source hashes and rows recorded; ETABS/OpenSees comparison not verified")
            self._gravity_action_log(
                "ETABS_BEAM_FORCE_PARTS_AUDITED",
                f"Parts={len(self.etabs_beam_forces_paths)}; rows={summary['unique_rows']}; "
                f"excluded_rows={summary['scanned_source_rows']-summary['source_rows']}; "
                f"CSV={summary['output']}; source_manifest={manifest}; "
                "reaction equivalence NOT VERIFIED")
            self.status_var.set(
                f"ETABS beam-force rows={summary['unique_rows']} from "
                f"{len(self.etabs_beam_forces_paths)} parts; reactions NOT VERIFIED")
            messagebox.showinfo(
                "ETABS beam-force source audit",
                f"Consolidated {summary['unique_rows']} station rows.\n"
                f"Results: {stage}\nSource registry: {manifest}\n"
                "No changes to loads, supports, stiffness or solver results.",
                parent=self.win)
        except Exception as exc:
            messagebox.showerror("ETABS beam-force audit",str(exc),parent=self.win)

    def _build_combined_reference(self, *, analysis_only=False):
        """Read selected Excel lots into the existing private reference store."""
        from components.inputs.output_layout import export_root_for
        from components.inputs.output_contract import create_case_run, record_case_status
        if getattr(self, "_combined_reference_busy", False):
            messagebox.showerror("Combined ETABS reference", "A combined reference import is already running", parent=self.win)
            return
        try:
            analysis_paths = tuple(self.etabs_analysis_paths)
            beam_paths = () if analysis_only else tuple(self.etabs_beam_forces_paths)
            if not self.model_var.get() or not analysis_paths:
                raise ValueError("Select the current model and its analysis Excel lot(s) first")
            if not analysis_only and not beam_paths:
                raise ValueError("Select current model and all analysis/beam Excel files together first")
            root = export_root_for(Path(self.model_var.get()).resolve().parent)
            kind = "ANALYSIS_LOT_REFERENCE" if analysis_only else "COMBINED_REFERENCE"
            stage = create_case_run(root, "ETABS_EXPORT", kind, state="SOURCE_ONLY")
            destination = stage / "02_RESULTS" / "ETABS_REFERENCE"
            log_path = stage / "01_LOGS" / "combined_reference.log"
            runner = _runtime_repo_root() / "tools" / "REGISTER_CURRENT_ETABS_TABLES.py"
            command = [sys.executable, str(runner), "--analysis-reference",
                       *map(str, analysis_paths), "--reference-storage", "sqlite",
                       "--reference-output", str(destination)]
            if beam_paths:
                command.extend(("--reference-beams", *map(str, beam_paths)))
            import queue
            results = queue.SimpleQueue()
            self._combined_reference_busy = True
            self.status_var.set("Reading ETABS Excel workbooks. Progress log: " + str(log_path))
            record_case_status(stage, "RUNNING", message="Reading original workbook sources")

            def worker():
                try:
                    with log_path.open("w", encoding="utf-8") as stream:
                        result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=False)
                    if result.returncode != 0:
                        raise RuntimeError("Combined importer failed; see " + str(log_path))
                    if analysis_only:
                        index = destination / "ETABS_ANALYSIS_REFERENCE.private.json"
                        data = json.loads(index.read_text(encoding="utf-8"))
                        coverage = {"analysis_tables": len(data["tables"])}
                    else:
                        from components.inputs.etabs_table_bundle import CombinedReference
                        index = destination / "ETABS_COMBINED_REFERENCE.private.json"
                        coverage = CombinedReference(index).coverage()
                    record_case_status(stage, "INCOMPLETE", message="Reference bytes checked; native acceptance pending")
                    results.put((index, coverage, None))
                except Exception as exc:
                    try:
                        record_case_status(stage, "FAILED", message="Combined reference import failed")
                    finally:
                        results.put((None, None, str(exc)))

            def poll():
                try:
                    index, coverage, error = results.get_nowait()
                except queue.Empty:
                    self.win.after(250, poll)
                    return
                self._combined_reference_busy = False
                if error:
                    self.status_var.set("Combined reference failed; see " + str(log_path))
                    messagebox.showerror("Combined ETABS reference", error, parent=self.win)
                else:
                    self.status_var.set("Reference bytes verified; native acceptance pending: " + str(index))
                    if analysis_only:
                        detail = f"Read {coverage['analysis_tables']} analysis tables.\nReference: {index}"
                    else:
                        detail = (f"{coverage['analysis_tables']} analysis tables and "
                                  f"{coverage['beam_unique_rows']} unique beam rows.\n"
                                  f"Readiness dashboard index: {index}")
                    messagebox.showinfo("ETABS Excel reference", detail, parent=self.win)

            threading.Thread(target=worker, daemon=True).start()
            self.win.after(250, poll)
        except Exception as exc:
            self._combined_reference_busy = False
            messagebox.showerror("Combined ETABS reference", str(exc), parent=self.win)

    def _stage_selected_etabs_workbooks(self):
        """Copy both user-chosen native Excel inputs into this selected export."""
        from components.inputs.gravity_evidence_stage import stage_gravity_workbooks
        try:
            if not self.model_var.get():
                raise ValueError('Select or auto-detect the current assembled model first')
            assignment = self.etabs_native_assignment_var.get().strip()
            full = self.etabs_full_table_var.get().strip()
            if not assignment or not full:
                raise ValueError('Select BOTH the assignment and compressed full-table XLSX files')
            folder = Path(self.model_var.get()).resolve().parent
            path = stage_gravity_workbooks(folder, assignment=assignment,
                                          full_table=full,
                                          source_edb=self.etabs_edb_path.get().strip() or None)
            self._gravity_action_log('ETABS_WORKBOOKS_STAGED',
                                     'Raw Excel bytes preserved; ETABS load/reaction equivalence still pending: '+str(path))
            messagebox.showinfo('Local Excel evidence staged',
                'Both native workbooks copied without modifying content or formatting.\n'
                'SHA256 manifest:\n'+str(path)+
                '\n\nThis does not certify ETABS/OpenSees equivalence.',parent=self.win)
        except Exception as exc:
            messagebox.showerror('ETABS workbook staging',str(exc),parent=self.win)

    def _view_saved_case(self):
        """Display only the selected fingerprint-checked saved 32/76/97 run."""
        try:
            result = self._selected_result_path()
            from OpenSees_Research_UI_V123 import gravity_figures, embed_figures
            payload = json.loads(result.read_text(encoding='utf-8-sig'))
            scenario=self._selected_wall_support_strategy()
            expected={"ETABS_NONZERO_REACTION_DIAGNOSTIC":32,
                      "ETABS_SOURCE_SUPPORTS":76,
                      "CONTINUOUS_WALL_BASE_FIXED":97}[scenario]
            actual=len(payload.get("reactions", []))
            if payload.get("wall_support_strategy") != scenario or actual != expected:
                raise ValueError("Stored case is not the selected support setup: "
                                 f"requested={scenario}/{expected}, solved="
                                 f"{payload.get('wall_support_strategy')}/{actual}")
            self.gravity_plot_identity.set(
                f"SAVED CASE: {scenario} | {actual} supports | "
                f"gravity={payload.get('gravity_profile')} | {self._saved_case_source()[2]} | "
                f"stiffness={payload['report'].get('stiffness_basis', 'UNRECORDED')} | source={result} | "
                "numerical solve only; ETABS equivalence is NOT certified")
            # Plot generation also writes PNG/PDF: keep saved run evidence intact.
            import tempfile
            with tempfile.TemporaryDirectory(prefix='gravity_view_') as temporary:
                figures, _, _ = gravity_figures(payload, Path(temporary))
            embed_figures(self.plot_canvas_frame, figures)
            self.nb.select(self.plot_tab)
            self.status_var.set('Viewing saved '+str(payload['wall_support_strategy'])+' | '+str(result))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror('Saved gravity case', str(exc), parent=self.win)

    def _select_reaction_nodes(self):
        """Inspect and export an exact subset of SAVED support reactions.

        This viewer never changes restraint topology or re-solves gravity.
        Unselected nodes remain in the original immutable run JSON.
        """
        try:
            result = self._selected_result_path()
            payload = json.loads(result.read_text(encoding="utf-8-sig"))
            reactions = payload.get("reactions", [])
            if not reactions:
                raise ValueError("Selected gravity result contains no support reactions.")
            import csv
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
            win = tk.Toplevel(self.win)
            win.title("Select gravity reaction nodes — saved solution only")
            win.geometry("1040x720")
            toolbar = ttk.Frame(win)
            toolbar.pack(fill="x", padx=8, pady=6)
            query = tk.StringVar()
            ttk.Label(toolbar, text="Search node tag").pack(side="left")
            ttk.Entry(toolbar, textvariable=query, width=22).pack(side="left", padx=4)
            node_list = tk.Listbox(win, selectmode="extended", exportselection=False,
                                   height=10)
            sy = ttk.Scrollbar(win, orient="vertical", command=node_list.yview)
            node_list.configure(yscrollcommand=sy.set)
            sy.pack(side="right", fill="y")
            node_list.pack(fill="x", padx=8, pady=4)
            ordered = sorted(reactions, key=lambda r: int(r["node_tag"]))
            visible = []
            selected_tags = set()
            def refresh(*_):
                selected_tags.update(
                    int(visible[i]["node_tag"]) for i in node_list.curselection())
                node_list.delete(0, "end")
                visible.clear()
                for row in ordered:
                    tag = int(row["node_tag"])
                    if query.get().strip().casefold() not in str(tag).casefold():
                        continue
                    visible.append(row)
                    node_list.insert("end", f"Node {tag}  Rz={float(row['rz_kN']):.5g} kN")
                for i, row in enumerate(visible):
                    if int(row["node_tag"]) in selected_tags:
                        node_list.selection_set(i)
            query.trace_add("write", refresh)
            refresh()
            plot_host = ttk.Frame(win)
            plot_host.pack(fill="both", expand=True, padx=8, pady=6)
            controls = ttk.Frame(win)
            controls.pack(fill="x", padx=8, pady=6)
            def choose_all():
                node_list.selection_set(0, "end")
                selected_tags.update(int(row["node_tag"]) for row in visible)
            def clear_all():
                selected_tags.clear()
                node_list.selection_clear(0, "end")
            def selected():
                selected_tags.update(int(visible[i]["node_tag"]) for i in node_list.curselection())
                return [r for r in ordered if int(r["node_tag"]) in selected_tags]
            def draw():
                rows = selected()
                if not rows:
                    messagebox.showwarning("Select nodes", "Select at least one support node.", parent=win)
                    return
                for child in plot_host.winfo_children():
                    child.destroy()
                fig = Figure(figsize=(10, 5), layout="constrained")
                ax = fig.add_subplot()
                tags = [int(r["node_tag"]) for r in rows]
                ax.bar(range(len(rows)), [float(r["rz_kN"]) for r in rows])
                ax.set_xticks(range(len(rows)), [str(t) for t in tags], rotation=80)
                ax.set(xlabel="OpenSees support node tag",
                       ylabel="Rz (kN)", title="Saved gravity — selected node reactions")
                ax.grid(axis="y", alpha=0.25)
                canvas = FigureCanvasTkAgg(fig, master=plot_host)
                canvas.get_tk_widget().pack(fill="both", expand=True)
                NavigationToolbar2Tk(canvas, plot_host)
                canvas.draw()
            def export():
                rows = selected()
                if not rows:
                    messagebox.showwarning("Select nodes", "No selected nodes to export.", parent=win)
                    return
                from tkinter import filedialog
                target = filedialog.asksaveasfilename(
                    parent=win, defaultextension=".csv",
                    initialfile="Gravity_Selected_Node_Reactions.csv",
                    filetypes=[("CSV", "*.csv")])
                if not target:
                    return
                with open(target, "w", newline="", encoding="utf-8-sig") as h:
                    writer = csv.DictWriter(
                        h, fieldnames=["node_tag", "rx_kN", "ry_kN", "rz_kN"])
                    writer.writeheader()
                    writer.writerows({k: r.get(k, "") for k in writer.fieldnames}
                                     for r in rows)
            ttk.Button(controls, text="Select all filtered", command=choose_all).pack(side="left")
            ttk.Button(controls, text="Clear selection", command=clear_all).pack(side="left")
            ttk.Button(controls, text="Plot selected nodes", command=draw).pack(side="left")
            ttk.Button(controls, text="Export selected CSV", command=export).pack(side="left")
            ttk.Label(controls, text="Source: saved run, not ETABS-validated").pack(side="right")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Reaction node viewer", str(exc), parent=self.win)

    def _compare_three_saved_cases(self):
        """Review 32/76/97 as distinct solver states; never change model restraints."""
        try:
            if self._gravity_busy:
                raise ValueError('Finish the current gravity solver/exporter first.')
            from components.gravity.three_case_comparison import export_case_comparison
            from OpenSees_Research_UI_V123 import embed_figures
            report, out, figure = export_case_comparison(
                self.output_var.get(), self.model_var.get(),
                profile=self.gravity_profile_var.get())
            self.saved_result_basis_var.set(BUILDER_RESULT_BASIS)
            embed_figures(self.plot_canvas_frame, [('32 / 76 / 97 support comparison', figure)])
            self.gravity_plot_identity.set(f"Selected model builder | 32 / 76 / 97 support comparison | {out}")
            self.nb.select(self.plot_tab)
            self.status_var.set('Independent solved-case comparison: '+
                ', '.join(report['available_cases'])+' | '+str(out)+
                ' | NOT ETABS EQUIVALENCE')
            self._gravity_action_log('THREE_CASE_COMPARISON',str(out))
            messagebox.showinfo('Gravity support-case comparison',
                'Saved comparison Excel, JSON, CSV, PNG and PDF:\\n'+str(out)+
                '\\n\\nCompleted support configurations: '+
                ', '.join(report['available_cases'])+
                ('\\nMissing configurations: '+ '; '.join(report['missing_cases'])
                 if report['missing_cases'] else
                 '\\nAll requested 32/76/97 cases are present.')+
                '\\n\\nThis does NOT verify ETABS support fixities or local reactions.',
                parent=self.win)
        except Exception as exc:
            self._gravity_action_log('THREE_CASE_COMPARISON_ERROR',str(exc))
            messagebox.showerror('Gravity support-case comparison',str(exc),parent=self.win)

    def _audit_native_equivalence(self):
        """Produce a NEW source-specific restraint/end-offset audit; no model edit."""
        try:
            from components.validation.gravity_native_equivalence_preflight import export
            model=Path(self.model_var.get()).expanduser().resolve()
            if not model.is_file():
                raise FileNotFoundError("Select the original assembled OpenSees gravity model")
            root=Path(self.output_var.get()).expanduser().resolve()
            stamp=datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            from components.gravity.output_ownership import section
            output=section(root,"REVIEWS",create=True)/"Gravity_Native_Equivalence_Preflight"/stamp
            # Matching original source metadata must be in the selected model
            # export folder.  Do NOT select arbitrary previous reactions by glob.
            report=export(model.parent,output)
            self._gravity_action_log("NATIVE_EQUIVALENCE_PREFLIGHT",str(output))
            self.status_var.set("Native boundary/end-zone audit: "+str(output)+
                                " | Structural equivalence NOT VALIDATED")
            messagebox.showinfo("ETABS/OpenSees stiffness + support preflight",
                "Native source restraints and rigid end-zone audit saved:\n"+
                str(output)+"\n\nOriginally restrained but excluded by the 32-node case: "+
                str(report["released_by_primary32_count"])+
                "\nNative rigid end zones needing stiffness review: "+
                str(report["native_frame_rigid_end_zone_review_count"])+
                "\n\nThis is a read-only audit, NOT an ETABS equivalence pass.",
                parent=self.win)
        except Exception as exc:
            self._gravity_action_log("NATIVE_EQUIVALENCE_PREFLIGHT_ERROR",str(exc))
            messagebox.showerror("Native equivalence audit",str(exc),parent=self.win)

    def _set_gravity_operation(self,state,detail=""):
        """Make solver/export process state obvious without implying ETABS acceptance.

        These colors describe the process only. Green is not an
        engineering validation, even if internal equilibrium passes.

        References:
            [REF REVIEW_MAIN/01_GRAVITY/20261112_GRAVITY_GUI_AND_LOAD_PATH_EVIDENCE_REVIEW.md]
        """
        self.gravity_operation_state.set(
            state+" | "+str(detail)+
            " | PROCESS STATUS ONLY — ETABS equivalence not inferred")
        colors={
            "RUNNING":("#155e75","#e0f2fe"),
            "FINISHED":("#166534","#dcfce7"),
            "BLOCKED":("#991b1b","#fee2e2"),
            "MISMATCH":("#991b1b","#fee2e2"),
            "CANCELLED":("#92400e","#fef3c7"),
            "IDLE":("#374151","#f3f4f6"),
        }
        if hasattr(self,"gravity_operation_badge"):
            foreground,background=colors.get(state,colors["IDLE"])
            self.gravity_operation_badge.configure(
                fg=foreground,bg=background)
        if state=="RUNNING":
            self.gravity_busy_bar.start(15)
        else:
            self.gravity_busy_bar.stop()

    def _rebuild_elastic_settings(self, source, *, custom=False):
        """Resolve the explicitly requested diagnostic settings for this model state."""
        from components.inputs.project_workbooks import source_limit_state
        from components.model.elastic_conversion_settings import read_comparison_settings
        state, evidence = source_limit_state(source)
        if state not in ("ULS", "SLS"):
            raise ValueError("Identify the source ULS/SLS state before elastic rebuild: "+evidence)
        staged = source/"02_MODEL"/"SETTINGS"/"ETABS_ELASTIC_COMPARISON"
        candidate = staged/f"ETABS_Elastic_Comparison_{state}_Diagnostic.json"
        reference = _runtime_repo_root()/"docs"/"validation"/"20261121_native_gravity_uls.json"
        if not candidate.is_file() and state=="ULS":
            candidate=reference
        if not custom and candidate.is_file():
            settings=read_comparison_settings(candidate)
            if state in settings:
                self._gravity_action_log("AUTO_ELASTIC_SETTINGS",
                    f"{state} diagnostic settings (not native stiffness validation): {candidate}")
                return str(candidate)
        selected=filedialog.askopenfilename(
            parent=self.win,title=f"Select {state} ETABS elastic comparison settings",
            initialdir=str(candidate.parent if candidate.is_file() else source),
            initialfile=candidate.name if candidate.is_file() else "",
            filetypes=[("Elastic stiffness settings","*.json")])
        if not selected:
            return None
        if state not in read_comparison_settings(selected):
            raise ValueError("Selected elastic settings do not cover source state "+state)
        return selected

    def _rebuild_assignment_workbook(self, source):
        """Use existing native sheets first; browse only if evidence is missing."""
        from components.inputs.etabs_table_bundle import _REQUIRED_ASSIGNMENT_SHEETS
        from components.inputs.gravity_evidence_stage import staged_gravity_workbooks
        from components.inputs.project_workbooks import registered_project_source
        from openpyxl import load_workbook

        def checked(raw):
            if not raw:
                return None
            path=Path(raw).expanduser()
            if not path.is_file() or path.suffix.lower() not in (".xlsx",".xlsm"):
                return None
            try:
                book=load_workbook(path,read_only=True,data_only=True)
                try:
                    return str(path.resolve()) if set(_REQUIRED_ASSIGNMENT_SHEETS).issubset(book.sheetnames) else None
                finally:
                    book.close()
            except Exception as exc:
                self._gravity_action_log("ASSIGNMENT_CANDIDATE_REJECTED",str(exc))
                return None

        # Explicitly selected assignment has precedence; registered/staged
        # evidence is tied to the original export, not the rebuilt variant.
        raw=self.etabs_native_assignment_var.get().strip()
        selected=checked(raw)
        if raw and not selected:
            self._gravity_action_log("ASSIGNMENT_CANDIDATE_REJECTED",
                "Selected assignment missing or lacks required native sheets")
        if not selected:
            staged=staged_gravity_workbooks(source)
            for role in ("etabs_assignment","etabs_full_table"):
                selected=checked(staged.get(role))
                if not selected:
                    selected=checked(registered_project_source(source,role,missing_lfs="skip"))
                if selected:
                    break
        if not selected:
            selected=checked(self.etabs_full_table_var.get().strip())
        if selected:
            self.etabs_native_assignment_var.set(selected)
            self._gravity_action_log("AUTO_NATIVE_ASSIGNMENT_CANDIDATE",
                "Reusing workbook with required native sheets; crosswalk still required: "+selected)
            return selected

        full=Path(self.etabs_full_table_var.get().strip()).expanduser()
        edb=Path(self.etabs_edb_path.get().strip()).expanduser()
        initial=full.parent if full.is_file() else edb.parent if edb.is_file() else source
        selected=filedialog.askopenfilename(
            parent=self.win,title="Original ETABS frame/material assignment workbook",
            initialdir=str(initial),
            filetypes=[("Original ETABS full assignment Excel","*.xlsx *.xlsm")])
        if not selected:
            return None
        validated=checked(selected)
        if not validated:
            raise ValueError("Select a genuine ETABS workbook containing all eight required material, frame, offset and load assignment sheets.")
        self.etabs_native_assignment_var.set(validated)
        return validated

    def _rebuild_verified_clear_beam(self, *, auto=False, elastic_comparison=False,
                                     custom_elastic_settings=False):
        """Recreate model in a new folder; never change original EDB/export.

        Auto mode is for the primary Run button only when a source has an
        explicitly unverified/gross beam policy. The required source workbook
        remains independently verified; no arbitrary guess is permitted.
        """
        if self._gravity_busy:
            messagebox.showwarning("Another process running",
                                   "Finish the current gravity process first.",
                                   parent=self.win)
            return
        model=Path(self.model_var.get()).expanduser()
        if not model.is_file():
            messagebox.showerror("Select source model","Select the current exported model first.",parent=self.win)
            return
        from components.gravity.output_ownership import rebuild_source_folder
        try:
            source = rebuild_source_folder(model)
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror('Select a source export', str(exc), parent=self.win)
            return
        settings=None
        try:
            if elastic_comparison:
                settings=self._rebuild_elastic_settings(source,custom=custom_elastic_settings)
                if not settings:
                    return
            native=self._rebuild_assignment_workbook(source)
            if not native:
                return
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Rebuild inputs need review",str(exc),parent=self.win)
            return
        # Save a new immutable variant in this source export's 02_MODEL stage.
        # Do not create independent sibling exports which lose ownership of
        # current geometry, source hashes and module result references.
        import datetime as _dt
        new=(source/"02_MODEL"/"REBUILDS"/"VERIFIED_CLEAR_BEAM"/
             _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ"))
        # In an exported copy the runtime contains components but not tools.
        # Run the rebuilt source implementation from the current updated repo.
        current_root=_runtime_repo_root()
        script=current_root/"tools"/"REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py"
        if not script.is_file():
            # Automatically find the user's downloaded *updated* repository.
            # Never execute an arbitrary PATH script; require matching modules.
            candidates=[]
            home=Path.home()
            candidates.extend([
                home/"Downloads"/"etabs-opensees-thesis-main",
                home/"Downloads"/"etabs-opensees-thesis",
                home/"Documents"/"GitHub"/"etabs-opensees-thesis",
                home/"etabs-opensees-thesis",
            ])
            for item in (home/"Downloads", home/"Documents"):
                if item.is_dir():
                    candidates.extend(sorted(
                        (d for d in item.glob("etabs-opensees-thesis*") if d.is_dir()),
                        key=lambda d:d.stat().st_mtime,reverse=True))
            for candidate in candidates:
                found=candidate/"tools"/"REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py"
                if (found.is_file() and
                    (candidate/"components"/"model"/"assembly.py").is_file() and
                    (candidate/"components"/"validation"/"etabs_assignment_gravity_audit.py").is_file()):
                    script=found
                    self._gravity_action_log("AUTO_REBUILD_SCRIPT",str(script))
                    break
        if not script.is_file():
            # An old saved runtime does not own the live repository tools/.
            # Ask for the existing verified script instead of falsely looking
            # under C:/Users/User/tools. Never silently fall back to an
            # arbitrary similarly named file on PATH or in Downloads.
            messagebox.showinfo("Choose current GitHub rebuild script",
                "This gravity GUI is running from an older saved runtime.\n"
                "Browse to your UPDATED etabs-opensees-thesis repository, "
                "then select:\n"
                "tools/REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py\n\n"
                "The script will run with its own repository components. "
                "Your existing source export and ETABS EDB remain unchanged.",
                parent=self.win)
            chosen=filedialog.askopenfilename(
                parent=self.win,
                title="Select tools/REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py from UPDATED repo",
                filetypes=[("Python source","*.py")])
            if not chosen:return
            script=Path(chosen).expanduser().resolve()
        current_root=script.parent.parent
        if (script.name!="REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py"
                or script.parent.name!="tools"
                or not (current_root/"components"/"model"/"assembly.py").is_file()
                or not (current_root/"components"/"validation"/
                        "etabs_assignment_gravity_audit.py").is_file()):
            messagebox.showerror("Incorrect rebuild script",
                "Select the script located inside the NEW GitHub repository:\n"
                ".../etabs-opensees-thesis/tools/"
                "REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py\n\n"
                "It must have the matching components/model and "
                "components/validation modules.\nSelected: "+str(script),
                parent=self.win)
            return
        self._gravity_busy=True
        self._set_gravity_operation("RUNNING","Verifying native ETABS workbook and rebuilding source")
        self._gravity_action_log("CORRECTED_EXPORT_START",
            "Original export="+str(source)+" | new variant="+str(new))
        def worker():
            try:
                command=[str(self.python_var.get()),"-u",str(script),
                    "--source-dir",str(source),
                    "--assignment-workbook",str(native),
                    "--dest-dir",str(new)]
                if settings:
                    command.extend(("--elastic-comparison-settings",settings))
                proc=subprocess.run(command,cwd=str(current_root),
                    text=True,capture_output=True,errors="replace",encoding="utf-8")
                logfile=new/"CLEAR_BEAM_REBUILD_GUI.log"
                if new.is_dir():
                    logfile.write_text(proc.stdout+"\n"+proc.stderr,
                                       encoding="utf-8")
                success=proc.returncode==0 and (
                    new/"OpenSees_Complete_Gravity_Model.py").is_file()
                msg=(proc.stderr or proc.stdout or "No process output")[-4000:]
                def finished():
                    self._gravity_busy=False
                    if success:
                        self.model_var.set(str(new/"OpenSees_Complete_Gravity_Model.py"))
                        self._set_gravity_operation("FINISHED",
                            "New source ready; gravity not yet solved | "+str(new))
                        self.status_var.set("NEW verified clear-beam source selected. "
                            "Automatically refreshing gravity support lists and source loads.")
                        self._gravity_action_log("CORRECTED_EXPORT_FINISHED",str(new))
                        self._read_code_inputs(show_error=False)
                        if auto:
                            self._gravity_action_log("AUTO_REBUILD_AND_RUN",
                                "Source rebuilt; running with verified selected support scenario.")
                            self.run()
                            return
                        stiffness_status=("Elastic stiffness comparison settings applied.\n"
                                          if settings else "")
                        messagebox.showinfo("New corrected model",
                            "Native ETABS beam evidence checked.\n"+stiffness_status+
                            "Run gravity on the newly selected model to compare support reactions.\n"+
                            str(new),parent=self.win)
                    else:
                        self._set_gravity_operation("BLOCKED",msg)
                        self._gravity_action_log("CORRECTED_EXPORT_BLOCKED",msg)
                        messagebox.showerror("Clear-beam rebuild blocked",msg,parent=self.win)
                self.win.after(0,finished)
            except Exception as exc:
                issue=str(exc)
                def failed():
                    self._gravity_busy=False
                    self._set_gravity_operation("BLOCKED",issue)
                    self._gravity_action_log("CORRECTED_EXPORT_BLOCKED",issue)
                self.win.after(0,failed)
        threading.Thread(target=worker,daemon=True).start()

    def _browse_file(self, variable, title, filetypes):
        p = filedialog.askopenfilename(parent=self.win, title=title, filetypes=filetypes)
        if p: variable.set(p)

    def _organize_existing_gravity_cases(self):
        """Publish previously solved cases without re-running any structural solver.

        References:
            [REF docs/source/components/gravity/reaction_case_registry.py.md]
        """
        try:
            from components.gravity.reaction_case_registry import (
                SCENARIO_SUPPORTS, current_case, publish_gravity_case_index)
            model = self.model_var.get().strip()
            if not model or not Path(model).is_file():
                raise ValueError("Select the original completed generated gravity model.")
            root = Path(self.output_var.get()).expanduser().resolve()
            profiles = ("GRAVITY_1.0D_1.0L", "AS_CONFIGURED")
            published = []
            for profile in profiles:
                for scenario in SCENARIO_SUPPORTS:
                    record = current_case(root, model, scenario=scenario,
                                          profile=profile)
                    if record:
                        published.append(str(publish_gravity_case_index(root, record)))
            if not published:
                raise ValueError("No matching 32/76/97 source-hash verified "
                                 "saved cases in the selected output root.")
            self._gravity_action_log("GRAVITY_ORGANIZED_INDEX",
                                     "\n".join(published))
            self.status_var.set(f"Indexed {len(published)} saved gravity cases; "
                                "original large solver files remain unchanged.")
            messagebox.showinfo("Gravity case indexes updated",
                "Metadata pointers updated (no duplicate plot copies):\n" +
                "\n".join(published) +
                "\n\nFull solver files and original previews remain at registered source paths.",
                parent=self.win)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Organize gravity cases", str(exc),
                                 parent=self.win)

    def _changed_saved_result_basis(self, *_):
        self.gravity_plot_identity.set("Saved result selection changed. Load the selected case plots to refresh.")
        self._refresh_case_reaction()

    def _edge_workspace(self, project):
        from components.gravity.native_edges import PROJECT_RUNS

        if project is not None and self._output_is_automatic:
            return project / PROJECT_RUNS
        output = self.output_var.get().strip()
        return Path(output).resolve() / "Verified_Wall_Edge" if output else None

    def _saved_case_source(self):
        """Resolve the workspace, builder and display basis shared by saved-result actions."""
        from components.gravity.native_edges import PROFILE, SCENARIO, project_saved_model
        from components.inputs.output_layout import export_root_for

        model = Path(self.model_var.get()).expanduser().resolve()
        workspace = Path(self.output_var.get()).expanduser().resolve()
        choice = self.saved_result_basis_var.get()
        explicit_mesh = WALL_EDGE_RESULT_BASES.get(choice)
        use_edge = (self._selected_wall_support_strategy() == SCENARIO
                    and self.gravity_profile_var.get() == PROFILE)
        if explicit_mesh and not use_edge:
            raise ValueError("Verified wall-edge results require 32 physical supports and full 1.0D + 1.0L")
        if model.is_file() and use_edge and (choice == AUTO_RESULT_BASIS or explicit_mesh):
            project = export_root_for(model.parent)
            root = self._edge_workspace(project)
            if root is not None:
                sizes = (explicit_mesh,) if explicit_mesh else tuple(WALL_EDGE_RESULT_BASES.values())
                for size in sizes:
                    native_workspace = root / f"MESH_{size:02}"
                    native_model = project_saved_model(project, native_workspace, size)
                    if native_model is not None:
                        return native_workspace, native_model, f"Verified wall edge MESH_{size:02}"
        if explicit_mesh:
            raise ValueError(f"{choice} has no indexed gravity result for this project")
        return workspace, model, BUILDER_RESULT_BASIS

    def _selected_result_path(self):
        """Resolve the selected model/profile/support case through its checked index.

        Never substitute another condition or infer results from a parent directory.

        References:
            [REF docs/source/components/gravity/reaction_case_registry.py.md]
        """
        from components.gravity.reaction_case_registry import current_case_diagnostic
        workspace, model, _ = self._saved_case_source()
        audit=current_case_diagnostic(
            workspace, model,
            scenario=self._selected_wall_support_strategy(),
            profile=self.gravity_profile_var.get())
        record=audit["result"]
        if record is None:
            raise ValueError(
                "No current completed gravity result for the selected model, "
                "load profile and support condition. "
                +audit["status"]+": "+audit["reason"]
                +" | Saved case index: "+str(audit.get("index","UNAVAILABLE")))
        return Path(record["result_path"])

    def _export_all_pages(self):
        try:
            result=self._selected_result_path()
            out=result.parent
            payload=json.loads(result.read_text(encoding='utf-8-sig'))
            if not payload.get('ok'):raise ValueError('A successful gravity result is required.')
            from OpenSees_Research_UI_V123 import gravity_figures
            if self._gravity_busy:
                messagebox.showwarning("Gravity busy",
                    "Finish the running solver/exporter before exporting action pages.",
                    parent=self.win)
                return
            self._gravity_busy=True
            self._set_gravity_operation("RUNNING","Exporting all member action PDF pages")
            self.status_var.set('Exporting all action pages (24 members per page); see progress indicator…')
            self.win.update_idletasks()
            def worker():
                try:
                    gravity_figures(payload,out,all_pages=True)
                    def complete():
                        self._gravity_busy=False
                        self._set_gravity_operation("FINISHED",
                            "All PDF action pages exported | "+str(out))
                        self.status_var.set("All end-action pages exported to Gravity_All_Local_End_Actions_V123.pdf")
                    self.win.after(0,complete)
                except Exception as exc:
                    text=str(exc)
                    def blocked():
                        self._gravity_busy=False
                        self._set_gravity_operation("BLOCKED","Action PDF: "+text)
                        self.status_var.set("Action PDF export failed: "+text)
                    self.win.after(0,blocked)
            threading.Thread(target=worker,daemon=True).start()
        except Exception as exc:messagebox.showerror('Action PDF export',str(exc),parent=self.win)

    def _open_output_folder(self):
        try:
            workspace, _, basis = self._saved_case_source()
            folder = self._selected_result_path().parent if basis in WALL_EDGE_RESULT_BASES else workspace
            if not folder.is_dir():
                raise ValueError("Output folder does not exist yet. Run gravity or choose an existing folder.")
            os.startfile(str(folder))
        except Exception as exc:
            messagebox.showerror("Could not open output folder", str(exc), parent=self.win)

    def _browse_dir(self):
        p = filedialog.askdirectory(parent=self.win, title="Choose one folder for all gravity outputs")
        if p:
            self._output_is_automatic = False
            self.output_var.set(p)

    def _gravity_action_log(self,stage,message):
        """Add bounded timestamped action messages to the existing Run log.

        without changing analysis values or solver state.

        References:
            [REF docs/review/GRAVITY_ETABS_COMPARISON.md] Audit API operations
        """
        stamp=datetime.now().astimezone().isoformat(timespec="seconds")
        line=f"[{stamp}] [{stage}] {message}"
        self.log.insert("end",line+"\n")
        self.log.see("end")
        try:
            from components.gravity.output_ownership import section
            target=Path(self.output_var.get()).expanduser().resolve()
            if target.is_dir():
                log_folder=section(target,"LOGS",create=True)
                with (log_folder/"Gravity_GUI_Actions.log").open("a",encoding="utf-8") as file:
                    file.write(line+"\n")
        except OSError:
            pass  # Logging must not interrupt the solver or output exports.
        self.win.update_idletasks()

    def _offline_etabs_table_compare(self):
        """Read previously completed ETABS spreadsheet; no COM or solver needed.

        References:
            [REF components/validation/gravity_etabs_offline.py]
        """
        try:
            source=Path(self.etabs_full_table_var.get()).expanduser().resolve()
            if not source.is_file():
                raise FileNotFoundError('Select the analyzed ETABS full table Excel export or Joint Reactions CSV')
            export_folder=Path(self.model_var.get()).expanduser().resolve().parent
            mapping=export_folder/'OpenSees_Element_Connectivity.json'
            if not mapping.is_file():
                raise FileNotFoundError('Missing source ETABS point mapping: '+str(mapping))
            from components.gravity.output_ownership import dual_runs_parent
            main=dual_runs_parent(self.output_var.get())
            if not main.is_dir():
                main=Path(self.output_var.get()).expanduser().resolve()/'Gravity_Wall_Base_Comparison'
            runs=sorted((x for x in main.glob('*') if
                         (x/'ETABS_SOURCE_SUPPORTS'/'Gravity_Result_V110.json').is_file()),
                        reverse=True)
            if not runs:raise FileNotFoundError(
                'Run BOTH wall-base gravity strategies first to generate current source and continuous results')
            root=runs[0]
            a=root/'ETABS_SOURCE_SUPPORTS'/'Gravity_Result_V110.json'
            b=root/'CONTINUOUS_WALL_BASE_FIXED'/'Gravity_Result_V110.json'
            if not b.is_file():raise FileNotFoundError('Missing continuous wall base result: '+str(b))
            dst=root/'ETABS_Full_Table_Offline_Comparison'
            self.nb.select(self.log_tab)
            self._gravity_action_log('ETABS_OFFLINE_START',
                'Reading native ETABS joint reaction table without COM: '+str(source))
            self._gravity_action_log('ETABS_OFFLINE_INPUTS',
                'OpenSees source+continuous runs: '+str(root))
            th=threading.Thread(target=self._offline_etabs_worker,
                args=(source,mapping,a,b,dst),daemon=True)
            th.start()
        except Exception as exc:
            messagebox.showerror('Offline ETABS gravity comparison',str(exc),parent=self.win)

    def _offline_etabs_worker(self,source,mapping,a,b,dst):
        try:
            from components.validation.gravity_etabs_offline import (
                compare_etabs_export,export_offline_comparison)
            current_case=self.etabs_case_var.get().strip()
            if current_case!="1. DL + LL":
                raise ValueError("Current 32/76/97 offline reference requires exact 1. DL + LL")
            # Keep the original root-level 76/97 workbook for compatibility.
            report=compare_etabs_export(source,mapping,a,b,case=current_case)
            export_offline_comparison(report,dst)
            from components.gravity.output_ownership import existing_index
            registry=existing_index(self.output_var.get(),"Gravity_Case_Reaction_Index.json")
            if registry.is_file():
                from components.validation.gravity_etabs_latest import run as run_current
                run_current(source,mapping,registry,dst)
                self._gravity_action_log("ETABS_OFFLINE_CURRENT",
                    "Saved PRIMARY_32 and ETABS_NODE_POSITION_76 comparisons with 97-node sensitivity in "+str(dst))
            else:
                self._gravity_action_log("ETABS_OFFLINE_REGISTRY_MISSING",
                    "Legacy 76/97 report saved; 32-node comparison omitted because registry missing: "+str(registry))
            self.win.after(0,lambda:self._offline_etabs_finished(report,dst,None))
        except Exception as exc:
            error=traceback.format_exc()
            self.win.after(0,lambda:self._offline_etabs_finished(None,dst,error))

    def _offline_etabs_finished(self,report,dst,error):
        if error is not None:
            self._gravity_action_log('ETABS_OFFLINE_ERROR',error)
            self.status_var.set('Offline ETABS comparison failed; review Run log')
            messagebox.showerror('Offline ETABS comparison',error[-1800:],
                                 parent=self.win)
            return
        top=report['rows'][:6]
        self._gravity_action_log('ETABS_OFFLINE_OUTPUT',str(dst))
        self._gravity_action_log('ETABS_OFFLINE_COMPLETE',
            'ETABS unique joints='+str(report['etabs_joint_records'])+
            ', matched OpenSees='+str(report['matched_source_nodes'])+
            ', total force difference='+str(report['difference_opensees_minus_etabs_kN'])+
            ' kN; output='+str(dst))
        for row in top:
            self._gravity_action_log('ETABS_NODE',
                'ETABS unique '+str(row['etabs_unique_name'])+
                ' → OpenSees '+str(row['opensees_node_tag'])+
                '; difference kN='+str(row['delta_source_minus_etabs_kN'])+
                '; status='+row['status'])
        self.status_var.set('Offline ETABS table comparison saved: '+str(dst))
        try:
            self._publish_gravity_evidence(dual_run=dst.parent)
        except Exception as exc:
            self._gravity_action_log('EVIDENCE_EXPORT_ERROR',
                'Offline data saved; evidence ZIP failed: '+str(exc))
        messagebox.showinfo('Offline ETABS gravity comparison',
            f"ETABS joints: {report['etabs_joint_records']}\n"
            f"Verified mapped supports: {report['matched_source_nodes']}\n"
            f"Total OpenSees − ETABS: {report['difference_opensees_minus_etabs_kN']:+,.3f} kN\n\n"
            "See the full per-point Excel and CSV results in:\n"+str(dst),
            parent=self.win)

    def _direct_etabs_gravity_compare(self):
        """Extract matching ETABS full gravity and compare without switching programs.

        References:
            [REF components/validation/gravity_etabs_direct.py connect_and_compare]
        """
        try:
            from components.validation.gravity_etabs_direct import connect_and_compare
            from components.gravity.native_edges import compare_saved_project_case
            from components.inputs.output_layout import export_root_for

            model=Path(self.model_var.get()).expanduser().resolve()
            if not model.is_file():raise ValueError("Select a generated OpenSees gravity model first")
            gravity=self._selected_result_path()
            # A globally balanced legacy shell run is not the native elastic
            # ETABS comparison. Warn *before* launching expensive ETABS COM.
            saved=json.loads(gravity.read_text(encoding="utf-8-sig"))
            if saved.get("report", {}).get("native_edge_gravity"):
                case = compare_saved_project_case(export_root_for(model.parent), gravity, saved)
                if self.etabs_case_var.get().strip() != case["case"]:
                    raise ValueError("Select the verified ETABS case " + case["case"])
                note = (f"Verified wall edge MESH_{case['mesh']:02} | {case['case']}\n"
                        f"{case['support_count']} matched physical supports\n"
                        f"Largest vertical difference: {case['peak_difference_kN']:,.3f} kN "
                        f"at ETABS joint {case['etabs_joint']}\n"
                        f"Joint comparison: {case['comparison_path']}\n"
                        "ETABS pointwise equivalence remains open.")
                self.status_var.set(note.split("\n")[0] + f" | peak {case['peak_difference_kN']:,.3f} kN")
                messagebox.showinfo("Saved ETABS/OpenSees wall-edge comparison", note, parent=self.win)
                return
            basis=saved.get("report",{}).get("stiffness_basis","UNRECORDED")
            if basis!="ETABS_ELASTIC_COMPARISON":
                if not messagebox.askyesno(
                        "Unmatched OpenSees stiffness — diagnostic only",
                        "Selected solved OpenSees stiffness basis: "+str(basis)+
                        "\n\nThis run is NOT a source-identical ETABS elastic "
                        "comparison. The previously measured gross-shell "
                        "result had support errors of approximately 3,041 kN. "
                        "The reviewed ETABS-elastic rebuild reduced that error "
                        "but still requires further constraint reconciliation."
                        "\n\nRecommended: Cancel and use 'Rebuild with "
                        "ETABS elastic settings', then rerun 32 supports "
                        "with the same 1.0D+1.0L load and compare the new model."
                        "\n\nContinue ONLY for a diagnostic comparison?",
                        parent=self.win):
                    self.status_var.set(
                        "Cancelled unmatched stiffness comparison; "
                        "use Rebuild with ETABS elastic settings")
                    return
            if self.gravity_profile_var.get()!="GRAVITY_1.0D_1.0L":
                raise ValueError("Direct gravity comparison requires GRAVITY_1.0D_1.0L")
            self.nb.select(self.log_tab)
            self._gravity_action_log("ETABS_START","Requesting direct ETABS/OpenSees gravity comparison")
            # COM runs on the main Tk thread. Owned ETABS instances are closed
            # in the direct API finally block, leaving user's ETABS untouched.
            self.status_var.set("Opening dedicated ETABS EDB and reading gravity results…")
            self.win.update_idletasks()
            comparison_out=gravity.parent/"Gravity_ETABS_OpenSees_Direct"
            alternate=bool(self.allow_alternate_edb.get())
            if self.run_missing_etabs_results.get():
                if not self.launch_etabs_for_gravity.get():
                    raise ValueError("Automatic analysis is permitted only for a private ETABS instance")
                if not messagebox.askyesno(
                    "Automatic ETABS analysis on a copy",
                    "If the selected ETABS EDB lacks gravity results, the program will "
                    "make a SHA256-verified working COPY of that EDB, then run ETABS "
                    "analysis on the copy.\n\n"
                    "The private working copy is configured for the required gravity cases. "
                    "The original source EDB will not be saved or analyzed. "
                    "The working EDB and its analysis files remain in the output folder.\n\n"
                    "Proceed?",parent=self.win):
                    self._gravity_action_log("ETABS_CANCELLED",
                        "User declined automatic analysis on isolated EDB copy")
                    return
            if alternate and not messagebox.askyesno(
                "Diagnostic comparison only",
                "You selected a different ETABS EDB from the original OpenSees export.\n\n"
                "This comparison can report gravity-reaction DIFFERENCES but cannot "
                "verify that the two models have identical geometry, loads, materials or supports.\n\n"
                "Continue with unverified alternate-model provenance?",
                parent=self.win):
                return
            with operation_timing(gravity.parent, "Gravity native ETABS comparison"):
                comp,out=connect_and_compare(model.parent,gravity,
                                  case=self.etabs_case_var.get().strip(),output_dir=comparison_out,
                                  allow_alternate_edb=alternate,
                                  launch_new_etabs=bool(self.launch_etabs_for_gravity.get()),
                                  etabs_edb_path=self.etabs_edb_path.get().strip() or None,
                                  etabs_exe_path=self.etabs_exe_path.get().strip() or None,
                                  run_if_missing=bool(self.run_missing_etabs_results.get()),
                                  log_callback=lambda line:self._gravity_action_log("ETABS_API",line))
            self._gravity_action_log("ETABS_SUCCESS","Comparison JSON, CSV and Excel exported: "+str(out))
            self._gravity_action_log("ETABS_OUTPUT_ETABS_JSON",str(out/"etabs_gravity.json"))
            self._gravity_action_log("ETABS_OUTPUT_COMPARISON",str(out/"Direct_Gravity_Comparison.json"))
            self._gravity_action_log("ETABS_OUTPUT_EXCEL",str(out/"ETABS_OpenSees_Direct_Gravity_Comparison.xlsx"))
            self._gravity_action_log("ETABS_OUTPUT_NATIVE_LOGS",str(out/"ETABS_Native_Analysis_Logs"))
            self.etabs_gravity_json_var.set(str(out/"etabs_gravity.json"))
            local=comp.get("node_comparison",{})
            max_local=local.get("max_absolute_nodal_difference_kN")
            if max_local is not None and max_local>1.0:
                self.status_var.set(
                    f"GRAVITY POINTWISE MISMATCH {max_local:,.3f} kN | "
                    "global balance is NOT structural equivalence | "+str(out))
            elif local.get("pointwise_screening_status","").startswith("NO_COMPLETE"):
                self.status_var.set(
                    "GRAVITY NODE AUDIT INCOMPLETE — support identities/axes "
                    "cannot be matched | "+str(out))
            else:
                self.status_var.set(
                    "Direct gravity comparison saved; structural equivalence "
                    "NOT CERTIFIED: "+str(out))
            try:
                self._publish_gravity_evidence(single_run=gravity.parent)
            except Exception as pack_exc:
                self._gravity_action_log("EVIDENCE_EXPORT_ERROR",
                    "ETABS direct extraction saved; automatic ZIP failed: "+str(pack_exc))
            note=(f"Support case: {comp['opensees_support_strategy']}\n"
                  f"Stiffness basis: {comp['opensees_stiffness_basis']}\n"
                  f"ETABS FZ = {comp['etabs_base_FZ_kN']:.3f} kN\n"
                  f"OpenSees RZ = {comp['opensees_support_FZ_kN']:.3f} kN\n"
                  f"Difference = {comp['difference_kN']:.3f} kN "
                  f"({comp['percent_difference']:.4f}%)\n\n"
                  "This is a global reaction check, not engineering acceptance.\n"
                  "Review partial support data and component loads.\n"
                  "Model identity: "+str(comp.get('model_identity_status','UNVERIFIED')))
            note+=f"\nETABS source: {comp['selected_etabs_edb']}\n"
            note+=f"SHA-256: {comp['selected_etabs_edb_sha256'][:16]}…"
            if comp['opensees_stiffness_basis']=='LEGACY_GROSS_SHELL':
                note+=("\n\nThis result uses gross OpenSees shell stiffness. "
                       "For the native stiffness comparison, rebuild with ETABS elastic settings "
                       "and solve gravity on that rebuilt export.")
            ranked=comp.get('top_node_discrepancies',[])
            if ranked:
                note+="\n\nLargest point differences at matched locations (ETABS - OpenSees):"
                for row in ranked[:5]:
                    note+=f"\nETABS {row['etabs_point']} / OpenSees {row['opensees_node']}: "
                    note+=f"{row['delta_etabs_minus_opensees_kN']:+.3f} kN"
            else:
                note+="\n\nNo one-to-one verified global-Z support pairs yet; review node audit."
            node_info=comp.get('node_comparison',{})
            if node_info:
                note+=f"\nMatched global-Z pairs: {node_info.get('valid_one_to_one_global_z_count',0)}"
                note+=f" | Ambiguous: {node_info.get('ambiguous_count',0)}"
                maximum=node_info.get("max_absolute_nodal_difference_kN")
                total_abs=node_info.get("sum_absolute_nodal_difference_kN")
                if maximum is not None and total_abs is not None:
                    note+=(
                        f"\nMAXIMUM absolute nodal difference: {maximum:,.3f} kN"
                        f"\nSUM of absolute nodal differences: {total_abs:,.3f} kN"
                        f"\nPointwise result: {node_info.get('pointwise_screening_status')}"
                        "\nWARNING: zero total imbalance does NOT mean nodal equivalence."
                    )
                    if maximum>1.0:
                        self._gravity_action_log(
                            "GRAVITY_POINTWISE_REACTION_MISMATCH",
                            f"max_abs={maximum:.6f} kN | sum_abs={total_abs:.6f} kN "
                            f"| source={comp.get('opensees_stiffness_basis')} "
                            "| DO NOT APPROVE EQUILIBRIUM AS MODEL EQUIVALENCE")
            messagebox.showinfo("Direct ETABS/OpenSees gravity comparison",note,parent=self.win)
        except Exception as exc:
            self._gravity_action_log("ETABS_ERROR",str(exc))
            self.nb.select(self.log_tab)
            self.status_var.set("Direct ETABS gravity extraction blocked: "+str(exc))
            messagebox.showerror("Direct ETABS gravity comparison",str(exc),parent=self.win)

    def _publish_gravity_evidence(self, *,single_run=None,dual_run=None,selected_case=False):
        """Create versioned ZIP + exact path log in the gravity output root.

        References:
            [REF components/gravity/evidence_workflow.py package_gravity_review]
        """
        from components.gravity.evidence_workflow import (
            package_gravity_review,path_log_entries)
        model, workspace = self.model_var.get(), self.output_var.get()
        etabs_json = self.etabs_gravity_json_var.get().strip() or None
        file_limit = 40
        if selected_case:
            workspace, model, basis = self._saved_case_source()
            if basis in WALL_EDGE_RESULT_BASES:
                from components.gravity.native_edges import compare_saved_project_case
                from components.inputs.output_layout import export_root_for

                result = Path(single_run) / "Gravity_Result_V110.json"
                payload = json.loads(result.read_bytes())
                comparison = compare_saved_project_case(export_root_for(Path(self.model_var.get()).parent),
                                                        result, payload)
                etabs_json = comparison["reference_path"]
                file_limit = 256
        report,paths=package_gravity_review(
            model, workspace, single_run=single_run, dual_run=dual_run,
            etabs_json=etabs_json, max_file_mb=file_limit)
        for stage,message in path_log_entries(paths,report):
            self._gravity_action_log(stage,message)
        self.status_var.set("UPLOAD ZIP: "+paths["upload_zip"])
        return report,paths

    def _export_organized_evidence(self):
        """Snapshot only.

        References:
            [REF docs/source/components/ui/organized_results.py.md]
        """
        if self._gravity_busy:
            messagebox.showwarning('Gravity busy','Finish the solver before packaging results.',
                                   parent=self.win)
            return
        from components.ui.organized_results import publish_organized_results
        try:
            gravity, model, _ = self._saved_case_source()
            if not model.is_file():
                raise FileNotFoundError('Choose the current generated OpenSees gravity model.')
            result=self._selected_result_path()
            from components.gravity.output_ownership import section
            from components.gravity.three_case_comparison import latest_case_comparison
            from components.inputs.project_output_layout import sha256_file
            destination_parent=section(gravity,'REVIEWS',create=True)/'Organized'
            comparison=latest_case_comparison(gravity,result,model,self.gravity_profile_var.get(),sha256_file(result))
            report=publish_organized_results(
                result.parent, gravity_root=comparison,
                destination_parent=destination_parent,
                selected_modules=('Gravity','Comparisons'),
                bundle_name='GRAVITY_REVIEW',
                archive_only=True, archive_destination=section(gravity,'UPLOADS',create=True))
            self._gravity_action_log('ORGANIZED_GRAVITY_ZIP',
                                     report['zip_files']['GRAVITY_REVIEW'])
            self.status_var.set('Gravity review ZIP: '+report['zip_files']['GRAVITY_REVIEW'])
            messagebox.showinfo('Organized gravity evidence',
                'Gravity review ZIP: '+report['zip_files']['GRAVITY_REVIEW']+
                ' | Manifest: '+report['manifest']+
                ' | Original solver outputs remain unchanged.',
                parent=self.win)
        except Exception as exc:
            self._gravity_action_log('ORGANIZED_EXPORT_ERROR',str(exc))
            messagebox.showerror('Organized evidence',str(exc),parent=self.win)

    def _export_comparison_bundle(self):
        """Prepare one central evidence ZIP and log its exact upload location."""
        try:
            report,paths=self._publish_gravity_evidence(
                single_run=self._selected_result_path().parent, selected_case=True)
            self.nb.select(self.log_tab)
            messagebox.showinfo(
                "Upload gravity evidence to ChatGPT",
                "ZIP FOR UPLOAD:\n"+paths["upload_zip"]+
                "\n\nFull index:\n"+paths["exact_file_paths"]+
                "\n\nRequired gates unresolved: "+str(report.get("missing_required_count",0))+
                " | Optional/not produced: "+str(report.get("not_produced_optional_count",0))+
                " | Oversize: "+str(len(report["oversize_skipped"]))+
                "\nThe optional count is NOT a list of missing outputs from this run. "+
                "See EVIDENCE_MANIFEST.json for separate categories.",parent=self.win)
        except Exception as exc:
            self._gravity_action_log("EVIDENCE_EXPORT_ERROR",str(exc))
            messagebox.showerror("Gravity evidence bundle",str(exc),parent=self.win)

    def _browse_file_or_dir_for_comparison(self):
        selected=filedialog.askdirectory(parent=self.win,title="Choose a NEW gravity evidence output folder")
        if selected:self.comparison_output_var.set(str(Path(selected)/"ETABS_OpenSees_Gravity_Comparison"))

    def _browse_model(self):
        p = filedialog.askopenfilename(parent=self.win, title="Select generated OpenSeesPy model script", filetypes=[("Python scripts", "*.py"), ("All files", "*.*")])
        if p:
            self.model_var.set(p)
            self._read_code_inputs(show_error=False)

    def _selected_gravity_evidence(self, model):
        """Read fresh unfactored source loads; never reuse the 0.30 preload total.

        Independent 1D+1L+roof-live comparison leaves seismic mass unchanged.

        References:
            [REF components/model/assembly.py apply_gravity_profile]
        """
        from OpenSees_Complete_Export_V118 import apply_gravity_profile
        from copy import deepcopy
        source=model.parent
        data_path=source/'OpenSees_Complete_Model_Data_V118.json'
        config_path=source/'OpenSees_Complete_Model_Config_V118.json'
        meta_path=source/'OpenSees_Source_Model_Metadata_V118.json'
        if not data_path.is_file() or not config_path.is_file():
            raise ValueError('Fresh model data/config needed to compute full 1.0D+1.0L gravity. Rebuild from current ETABS export.')
        data=json.loads(data_path.read_text(encoding='utf-8-sig'))
        cfg=json.loads(config_path.read_text(encoding='utf-8-sig'))
        meta=json.loads(meta_path.read_text(encoding='utf-8-sig')) if meta_path.is_file() else {}
        selected=self.gravity_profile_var.get()
        if selected=='GRAVITY_1.0D_1.0L':
            if not data.get('unfactored_patterns'):
                raise ValueError('No unfactored pattern ledger. Rebuild ETABS export; cannot use 0.30 source preload as full gravity.')
            context=apply_gravity_profile(data,cfg,selected,meta.get('pattern_types',{}))
            total=float(data['total_downward_load_kN'])
        elif selected=='AS_CONFIGURED':
            context=apply_gravity_profile(data,cfg,selected,meta.get('pattern_types',{}))
            total=float(data['total_downward_load_kN'])
        else:
            raise ValueError('Unknown gravity profile '+str(selected))
        return total,context,cfg

    def _read_code_inputs(self, show_error=True):
        """Read literal support/load metadata embedded by the model exporter."""
        try:
            model = Path(self.model_var.get()).expanduser().resolve()
            report_path = model.parent / 'OpenSees_Complete_Export_Report_V118.json'
            if model.name.startswith('OpenSees_Complete_') and report_path.is_file():
                report = json.loads(report_path.read_text(encoding='utf-8-sig'))
                if report.get('assembly_errors'):
                    raise ValueError('Model assembly blocked: ' + '; '.join(report['assembly_errors']) + '\nRebuild the export after resolving these inputs. Report: ' + str(report_path))
            tree = ast.parse(model.read_text(encoding="utf-8-sig"), filename=str(model))
            data = None
            for node in tree.body:
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "GRAVITY_GUI_INPUTS" for t in node.targets):
                    data = ast.literal_eval(node.value)
                    break
            if not isinstance(data, dict):
                raise ValueError("This script has no GRAVITY_GUI_INPUTS metadata. Select a generated model that contains that dictionary, or enter support/load inputs manually only after reviewing the model script.")
            supports = [int(x) for x in data.get("support_node_tags", [])]
            total, context, cfg = self._selected_gravity_evidence(model)
            if not supports:
                raise ValueError("No fixed support node tags were found in the generated code.")
            self.position_support_var.set(", ".join(map(str, supports)))
            from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32
            reaction_supports=sorted(PROJECT_PRIMARY_32)
            self.reaction_support_var.set(", ".join(map(str,reaction_supports)))
            self.reaction_support_verification_var.set(
                "32 project nodes predefined; original ETABS table not yet verified")
            source_table=self.etabs_full_table_var.get().strip()
            if source_table and Path(source_table).is_file():
                try:
                    from components.gravity.etabs_reaction_support_filter import classify_supports
                    model_data=json.loads((model.parent/'OpenSees_Complete_Model_Data_V118.json').read_text(encoding="utf-8-sig"))
                    topology=json.loads((model.parent/'OpenSees_Element_Connectivity.json').read_text(encoding="utf-8-sig"))
                    selected,filter_audit=classify_supports(source_table,topology,model_data['supports'])
                    reaction_supports=sorted(map(int,selected))
                    self.reaction_support_var.set(", ".join(map(str,reaction_supports)))
                    self.reaction_support_verification_var.set("SCREENING: 32 nonzero-reaction tags match selected ETABS output; 44 source restraints still exist")
                    self._gravity_action_log("ETABS_REACTION_FILTER",
                        f"Nonzero FZ support nodes={len(reaction_supports)}; excluded={filter_audit['released_support_count']}; original table={source_table}")
                except Exception as filter_error:
                    self.reaction_support_verification_var.set("NOT VERIFIED: "+str(filter_error))
                    if self._selected_wall_support_strategy()=="ETABS_NONZERO_REACTION_DIAGNOSTIC":
                        raise
            if self._selected_wall_support_strategy()=="ETABS_NONZERO_REACTION_DIAGNOSTIC":
                self.support_var.set(", ".join(map(str,reaction_supports)))
                if not source_table:
                    self.status_var.set("32 physical foundation support case selected; native 44 shear-wall mesh-point transfer remains unverified.")
            else:
                self.support_var.set(", ".join(map(str,supports)))
            if total is not None: self.load_var.set(f"{float(total):.8f}")
            self._refresh_case_reaction()
            if data.get("load_steps"): self.steps_var.set(str(int(data["load_steps"])))
            note = data.get("load_total_units_note", "")
            coverage = data.get("coverage_note", "")
            if hasattr(self,"storey_tree"):self._show_storey_loads()
            self.status_var.set("Gravity profile "+context['profile']+
                "; physical applied load="+str(total)+
                " kN independent of 32/76/97 support selection. Seismic mass independent.")
            if show_error:
                messagebox.showinfo("Values read from generated code", f"Active support tags: {self.support_var.get() or 'Missing original ETABS table for primary 32-node filter'}\nOriginal mapped support count: {len(supports)}\nPhysical applied gravity total: {total} kN\n\nThis applied source total does NOT change with the 32/76/97 restrained-node selection; only nodal reactions redistribute.\n\n{note}\n{coverage}\n\nThis auto-total only sums loads present in the generated model script.", parent=self.win)
            return data
        except Exception as exc:
            self.support_var.set('')
            from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32
            self.reaction_support_var.set(", ".join(map(str, sorted(PROJECT_PRIMARY_32))))
            self.reaction_support_verification_var.set("NOT VERIFIED: "+str(exc))
            self.position_support_var.set("")
            self.load_var.set('')
            self.solved_reaction_var.set("Not analyzed for this case")
            self.solved_reaction_status_var.set("Model input error — no verified reaction")
            if show_error: messagebox.showerror("Could not read gravity inputs", str(exc), parent=self.win)
            else: self.status_var.set(str(exc))
            return None


    def _build(self):
        from OpenSees_Research_UI_V123 import scrollable_form
        root = scrollable_form(self.win)
        ttk.Label(root, text="GRAVITY ANALYSIS — RUN, CHECK, PLOT AND EXPORT", font=("Segoe UI", 15, "bold")).pack(anchor="w")
        tk.Label(root, text="Incremental static gravity → support-reaction equilibrium → loadConst(time=0) → Matplotlib figures + Excel workbook", wraplength=1120, anchor="w", justify="left").pack(anchor="w", pady=(3, 9))
        direct = ttk.LabelFrame(root, text="A. DIRECT OPENSEES RUN: converted model only, no ETABS file, EDB or table needed", padding=8)
        direct.pack(fill="x", pady=(0, 6))
        ttk.Label(direct, text="Uses the model script, Python, output folder and gravity purpose chosen in section B. Reads nothing from ETABS; "
                  "result status DIRECT_OPENSEES_NUMERICAL_SOLVE_NOT_COMPARED_WITH_ETABS. Implementation: components/gravity/direct_opensees.py.",
                  wraplength=1050, justify="left").pack(anchor="w")
        direct_row = ttk.Frame(direct); direct_row.pack(fill="x", pady=3)
        self.direct_case_var = tk.StringVar(value="PHYSICAL_32")
        ttk.Label(direct_row, text="Support case").pack(side="left", padx=(0, 4))
        ttk.Combobox(direct_row, textvariable=self.direct_case_var, state="readonly", width=16,
                     values=("PHYSICAL_32", "SOURCE_76", "WALL_BASE_97")).pack(side="left")
        self.direct_run_button = ttk.Button(direct_row, text="Run direct OpenSees gravity (no ETABS)", command=self._run_direct_opensees)
        self.direct_run_button.pack(side="left", padx=8)
        self.direct_status_var = tk.StringVar(value="Not run.")
        ttk.Label(direct_row, textvariable=self.direct_status_var, wraplength=700).pack(side="left", padx=6)
        form = ttk.LabelFrame(root, text="B. Model, gravity inputs and ETABS COMPARISON (the ETABS items below are optional and only for comparison)", padding=8); form.pack(fill="x")
        self._path_row(form, "OpenSees model script", self.model_var, self._browse_model)
        tk.Label(form, text="V118 automatically selects OpenSees_Complete_Gravity_Model.py from the current export manifest. This entry builds the connected frame, slab/wall mesh, loads and mass. For older exports, use Rebuild assembled model from saved ETABS export in the main window first. Review OpenSees_Complete_Export_Report_V118.json for missing or unsupported inputs.", wraplength=1080, foreground="#9a3412", anchor="w", justify="left").pack(anchor="w", pady=(0, 6))
        self._path_row(form, "Python executable (with OpenSeesPy)", self.python_var, lambda: self._browse_file(self.python_var, "Select Python with OpenSeesPy", [("Python executable", "python.exe"), ("All files", "*.*")]))
        self._path_row(form, "All outputs folder", self.output_var, self._browse_dir)
        profile_row=ttk.Frame(form);profile_row.pack(fill="x",pady=4)
        ttk.Label(profile_row,text="Gravity run purpose:").pack(side="left",padx=(0,6))
        ttk.Combobox(profile_row,textvariable=self.gravity_profile_var,state="readonly",width=37,
                     values=("GRAVITY_1.0D_1.0L","AS_CONFIGURED")).pack(side="left")
        ttk.Label(profile_row,text="1.0D + 1.0L includes assigned roof live; configured is seismic preload.",
                  wraplength=520).pack(side="left",padx=8)
        self.gravity_profile_var.trace_add("write",lambda *_: self._read_code_inputs(show_error=False) if self.model_var.get() else None)
        wall_row=ttk.Frame(form);wall_row.pack(fill="x",pady=4)
        ttk.Label(wall_row,text="Gravity wall-base supports:").pack(side="left",padx=(0,6))
        ttk.Combobox(wall_row,textvariable=self.wall_support_strategy_var,
            state="readonly",width=38,
            values=("32 physical foundation supports (primary)","76 source-restraint points (diagnostic)","97 wall-base idealization (diagnostic)")).pack(side="left")
        ttk.Label(wall_row,text="32 joints are user-confirmed PHYSICAL FOUNDATIONS. The other 44 in the exported 76-point map are SHEAR-WALL MESH POINTS, NOT independent foundations. 76/97 are diagnostic restraints only; restoring 32 requires source wall-edge/MPC transfer verification before ETABS equivalence.",
                  wraplength=485).pack(side="left",padx=8)
        self._path_row(form, "Comparison bundle output folder (optional)", self.comparison_output_var,
                       lambda: self._browse_file_or_dir_for_comparison())
        case_row=ttk.Frame(form);case_row.pack(fill="x",pady=2)
        ttk.Label(case_row,text="ETABS exact gravity combination").pack(side="left",padx=(0,6))
        ttk.Entry(case_row,textvariable=self.etabs_case_var,width=32).pack(side="left")
        ttk.Label(case_row,text="Existing LINEAR ADD: Dead(1) + Live(1)",wraplength=420).pack(side="left",padx=8)
        ttk.Checkbutton(form,
          text="Open ETABS in a new dedicated instance; close after comparison WITHOUT saving (recommended)",
          variable=self.launch_etabs_for_gravity).pack(anchor="w",pady=(2,4))
        ttk.Checkbutton(form,
          text="If gravity results are missing, run ETABS on a verified private COPY of the original EDB (may run all enabled cases)",
          variable=self.run_missing_etabs_results).pack(anchor="w",pady=(2,4))
        self._path_row(form, "EDB to open (blank = exact source EDB)", self.etabs_edb_path,
                       lambda:self._browse_file(self.etabs_edb_path,
                           "Choose analyzed ETABS gravity model", [("ETABS model","*.edb")]))
        self._path_row(form, "ETABS.exe (optional; blank = registered ETABS)", self.etabs_exe_path,
                       lambda:self._browse_file(self.etabs_exe_path,
                           "Select ETABS.exe", [("ETABS executable","*.exe")]))
        ttk.Checkbutton(form,
          text="Use a separately saved ETABS gravity-copy EDB (diagnostic only; model equivalence UNVERIFIED)",
          variable=self.allow_alternate_edb).pack(anchor="w",pady=(2,4))
        self._path_row(form,"ETABS Joint Reactions source (XLSX or CSV)",
            self.etabs_full_table_var,self._choose_etabs_full_table)
        lot_controls = ttk.Frame(form)
        lot_controls.pack(anchor="w", pady=(2, 4))
        ttk.Button(lot_controls, text="Add analysis Excel lots…",
                   command=self._add_analysis_lots).pack(side="left")
        ttk.Button(lot_controls, text="Clear analysis lots",
                   command=self._clear_analysis_lots).pack(side="left", padx=6)
        ttk.Button(lot_controls, text="Read selected analysis lots",
                   command=lambda: self._build_combined_reference(analysis_only=True)).pack(side="left")
        ttk.Label(form, textvariable=self.etabs_lots_var, wraplength=1050).pack(anchor="w")
        self._path_row(form,
            "Original ETABS frame/material assignment XLSX (BEAM WEIGHT SOURCE)",
            self.etabs_native_assignment_var,
            lambda:self._browse_file(
                self.etabs_native_assignment_var,
                "Select ORIGINAL ETABS material/section/frame/end-offset assignment workbook",
                [("ETABS native assignment Excel","*.xlsx *.xlsm"),
                 ("All files","*.*")]))
        ttk.Label(form,
            text="Separate from the completed ETABS Joint Reactions workbook. "
                 "Required for the clear-beam rebuild: Material List by Object Type, "
                 "Frame Assigns - Summary and End Len Offsets. "
                 "Original workbook is READ ONLY; source hash and beam crosswalk are audited.",
            wraplength=1070,foreground="#9a3412",
            anchor="w",justify="left").pack(anchor="w",pady=(0,4))
        ttk.Button(form,
                   text="Select ALL ETABS Excel files together (Ctrl/Shift multi-select: Analysis + Assignment + Beam 1/2/3)",
                   command=self._choose_all_etabs_excel_sources).pack(anchor="w",pady=(2,5))
        ttk.Button(form, text="Build combined reference (all selected analysis + beam lots)",
                   command=self._build_combined_reference).pack(anchor="w", pady=(2,5))
        beam_row=ttk.Frame(form); beam_row.pack(fill="x",pady=(2,5))
        ttk.Button(beam_row,
                   text="Select ALL ETABS Element Forces - Beams Excel parts",
                   command=self._select_all_etabs_beam_force_workbooks).pack(side="left",padx=(0,8))
        ttk.Button(beam_row,
                   text="Auto-find Beam 1/2/3 in folder",
                   command=self._discover_etabs_beam_parts_folder).pack(side="left",padx=(0,8))
        ttk.Button(beam_row,
                   text="Validate + register + consolidate beam forces",
                   command=self._audit_all_etabs_beam_force_workbooks).pack(side="left")
        ttk.Label(form,
                  text="Use Ctrl/Shift-click for multiple workbooks, or the combined source selector above. "
                       "All selected beam-force worksheets are read-only sources; this action projects the exact chosen gravity case. "
                       "Output: 01_ETABS_EXPORT/RUNS/SOURCE_ONLY/BEAM_FORCES/<run-id>/02_RESULTS. "
                       "Consolidation verifies exported station rows, NOT OpenSees reaction equivalence.",
                  wraplength=1050,anchor="w",justify="left").pack(anchor="w")
        ttk.Button(form,
            text="Stage BOTH selected ETABS XLSX files locally (SHA256, no LFS)",
            command=self._stage_selected_etabs_workbooks).pack(anchor="w",pady=(2,5))
        ttk.Button(form,text="Compare saved ETABS tables vs BOTH OpenSees gravity cases (no ETABS API)",
                   command=self._offline_etabs_table_compare).pack(anchor="w",pady=(3,5))
        self._path_row(form, "ETABS gravity results JSON (optional)", self.etabs_gravity_json_var,
                       lambda: self._browse_file(self.etabs_gravity_json_var,
                          "Select matching ETABS gravity results JSON", [("JSON", "*.json")]))
        ttk.Button(form, text="Read BOTH support lists and gravity load (original ETABS table required for reaction filter)", command=self._read_code_inputs).pack(anchor="w", pady=(4, 2))
        separate=ttk.Frame(form);separate.pack(fill="x",pady=(3,2))
        ttk.Label(separate,text="Primary gravity — 32 ETABS reaction-bearing joints").grid(row=0,column=0,sticky="w",padx=4)
        ttk.Entry(separate,textvariable=self.reaction_support_var,width=98,state="readonly").grid(row=0,column=1,sticky="ew",padx=4)
        ttk.Label(separate,textvariable=self.reaction_support_verification_var,wraplength=300).grid(row=0,column=2,sticky="w",padx=4)
        ttk.Label(separate,text="ETABS Node Position — original 76 mapped supports").grid(row=1,column=0,sticky="w",padx=4)
        ttk.Entry(separate,textvariable=self.position_support_var,width=98,state="readonly").grid(row=1,column=1,sticky="ew",padx=4)
        separate.columnconfigure(1,weight=1)
        inputs = ttk.Frame(form); inputs.pack(fill="x", pady=(5, 2))
        ttk.Label(inputs, text="ACTIVE run support nodes (auto-selected)").grid(row=0, column=0, sticky="w", padx=4)
        ttk.Entry(inputs, textvariable=self.support_var, width=36).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Label(inputs, text="Applied downward gravity load (kN)").grid(row=0, column=2, sticky="w", padx=4)
        ttk.Entry(inputs, textvariable=self.load_var, width=16, state="readonly").grid(row=0, column=3, sticky="w", padx=4)
        ttk.Label(inputs, text="Support case (solved reaction)").grid(row=1, column=0, sticky="w", padx=4, pady=(5,0))
        ttk.Combobox(inputs, textvariable=self.wall_support_strategy_var, state="readonly", width=39,
            values=("32 physical foundation supports (primary)",
                    "76 source-restraint points (diagnostic)",
                    "97 wall-base idealization (diagnostic)")).grid(row=1, column=1, sticky="w", padx=4, pady=(5,0))
        ttk.Label(inputs, text="Solved vertical support reaction (kN)").grid(
            row=1,column=2,sticky="w",padx=4,pady=(5,0))
        ttk.Entry(inputs,textvariable=self.solved_reaction_var,state="readonly",width=22).grid(
            row=1,column=3,sticky="w",padx=4,pady=(5,0))
        ttk.Label(inputs,textvariable=self.solved_reaction_status_var,wraplength=390).grid(
            row=2,column=1,columnspan=5,sticky="w",padx=4,pady=(4,0))
        ttk.Label(inputs, text="Load steps").grid(row=0, column=4, sticky="w", padx=4)
        ttk.Entry(inputs, textvariable=self.steps_var, width=6).grid(row=0, column=5, sticky="w", padx=4)
        inputs.columnconfigure(1, weight=1)
        tk.Label(form, text="Applied gravity is derived from the 1.0D+1.0L or configured load ledger; changing support restraints does NOT change applied gravity. The selected case reaction field shows only the sum of solved OpenSees nodeReaction(n,3) for that exact 32-, 76- or 97-node result. Check equilibrium after convergence; do not use reactions to overwrite applied loads.", wraplength=1080, anchor="w", justify="left").pack(anchor="w", pady=(4, 2))
        tk.Label(root, text="V118 integrates source frame/area loads and geometric self-weight with the source load-pattern multipliers. Equilibrium checks the assembled sources; compare total reactions, self-weight overlap conventions and story masses with ETABS. Review unsupported actions and material assumptions in the export report.", foreground="#9a3412", wraplength=1120, anchor="w", justify="left").pack(anchor="w", pady=4)
        tk.Checkbutton(root, text="I reviewed the model and confirmed the total downward load includes each gravity source once (self-weight, slabs/walls, frame loads and device weights as applicable).", variable=self.coverage_confirmed, wraplength=1080, anchor="w", justify="left").pack(anchor="w", pady=(0, 7))
        bar = ttk.Frame(root); bar.pack(fill="x", pady=(0, 7))
        self.run_button = ttk.Button(bar, text="Run selected model builder gravity + export", command=self.run)
        self.run_button.pack(side="left")
        self.batch_run_button=ttk.Button(bar,text="Run 76 + 97 supports | full gravity",
                   command=self.run_both_wall_supports)
        self.batch_run_button.pack(side="left",padx=5)
        ttk.Button(bar,text="REBUILD verified beam weight in NEW folder",
                   command=self._rebuild_verified_clear_beam).pack(side="left",padx=5)
        elastic_actions=ttk.Frame(root)
        elastic_actions.pack(anchor="w",pady=(0,7))
        ttk.Button(elastic_actions,text="Rebuild with ETABS elastic settings (auto)",
                   command=lambda:self._rebuild_verified_clear_beam(elastic_comparison=True)
                   ).pack(side="left")
        ttk.Button(elastic_actions,text="Rebuild + run selected gravity case",
                   command=lambda:self._rebuild_verified_clear_beam(
                       elastic_comparison=True,auto=True)
                   ).pack(side="left",padx=5)
        ttk.Button(elastic_actions,text="Custom elastic JSON...",
                   command=lambda:self._rebuild_verified_clear_beam(
                       elastic_comparison=True,custom_elastic_settings=True)
                   ).pack(side="left",padx=5)
        ttk.Button(elastic_actions, text="Run verified wall-edge gravity meshes",
                   command=self._run_verified_edge_meshes).pack(side="left", padx=5)
        ttk.Label(bar,text="Selected condition: ").pack(side="left",padx=(12,2))
        ttk.Label(bar,textvariable=self.gravity_profile_var).pack(side="left")
        ttk.Label(bar,textvariable=self.wall_support_strategy_var).pack(side="left",padx=8)
        # Three single-purpose action pages keep launch actions discoverable
        # without duplicating prominent call-to-action buttons across rows.
        # All existing callbacks remain unchanged; only their grouping changes.
        actions=ttk.LabelFrame(root,text="2. Results, independent verification and evidence")
        actions.pack(fill="x",pady=(0,4))
        action_tabs=ttk.Notebook(actions)
        action_tabs.pack(fill="x",padx=6,pady=5)
        results_page=ttk.Frame(action_tabs,padding=6)
        verification_page=ttk.Frame(action_tabs,padding=6)
        exports_page=ttk.Frame(action_tabs,padding=6)
        action_tabs.add(results_page,text="Review saved results")
        action_tabs.add(verification_page,text="Verify ETABS and load path")
        action_tabs.add(exports_page,text="Reports and evidence")
        def action_button(parent,text,command,row,col):
            control=ttk.Button(parent,text=text,command=command)
            control.grid(row=row,column=col,sticky="ew",padx=4,pady=4)
            return control
        for page in (results_page,verification_page,exports_page):
            page.columnconfigure(0,weight=1,uniform="actions")
            page.columnconfigure(1,weight=1,uniform="actions")
        action_button(results_page,"Open saved 32 / 76 / 97 case",
                      self._view_saved_case,0,0)
        action_button(results_page,"Compare builder support scenarios + Excel",
                      self._compare_three_saved_cases,0,1)
        action_button(results_page,"Organize existing 32 / 76 / 97 outputs",
                      self._organize_existing_gravity_cases,1,0)
        action_button(verification_page,"Audit support DOFs and rigid zones",
                      self._audit_native_equivalence,0,0)
        action_button(verification_page,"Compare selected gravity result with ETABS",
                      self._direct_etabs_gravity_compare,0,1)
        def load_path():
            try:
                path=__import__('OpenSees_Load_Path_V141').export(Path(self.model_var.get()).parent)
                __import__('os').startfile(str(path))
            except Exception as exc:
                messagebox.showerror('Slab load path',str(exc),parent=self.win)
        action_button(verification_page,"Slab load path / formulas",
                      load_path,1,0)
        action_button(verification_page, "Choose wall-edge inputs…",
                      lambda: self._run_verified_edge_meshes(browse=True), 1, 1)
        action_button(exports_page,"Export member-action PDF pages",
                      self._export_all_pages,0,0)
        action_button(exports_page,"Bundle gravity evidence ZIP",
                      self._export_comparison_bundle,0,1)
        action_button(exports_page,"Export all-module ZIPs",
                      self._export_organized_evidence,1,0)
        action_button(exports_page,"Open output folder",
                      self._open_output_folder,1,1)
        self.gravity_busy_bar=ttk.Progressbar(root,mode="indeterminate")
        self.gravity_busy_bar.pack(fill="x",padx=5,pady=(0,2))
        self.gravity_operation_badge=tk.Label(
            root,textvariable=self.gravity_operation_state,
            fg="#374151",bg="#f3f4f6",anchor="w",
            font=("Segoe UI",10,"bold"),wraplength=1100,padx=8,pady=5)
        self.gravity_operation_badge.pack(fill="x",padx=5,pady=(0,3))
        ttk.Label(root, textvariable=self.status_var,wraplength=1100).pack(fill="x",pady=(0,5))
        self.nb = ttk.Notebook(root); self.nb.pack(fill="both", expand=True)
        self.plot_tab = ttk.Frame(self.nb); self.nb.add(self.plot_tab, text="Matplotlib results")
        # The embedded plot utility destroys its own children at refresh.
        # Keep selector controls in a persistent parent ABOVE that canvas host.
        plot_toolbar = ttk.Frame(self.plot_tab)
        plot_toolbar.pack(fill="x", padx=5, pady=3)
        ttk.Label(plot_toolbar, text="Support setup:").pack(side="left", padx=(0, 5))
        ttk.Combobox(plot_toolbar, textvariable=self.wall_support_strategy_var,
            values=("32 physical foundation supports (primary)",
                    "76 source-restraint points (diagnostic)",
                    "97 wall-base idealization (diagnostic)"),
            state="readonly", width=38).pack(side="left", padx=4)
        result_toolbar = ttk.Frame(self.plot_tab)
        result_toolbar.pack(fill="x", padx=5, pady=3)
        ttk.Label(result_toolbar, text="Saved result basis:").pack(side="left", padx=(0, 5))
        ttk.Combobox(result_toolbar, textvariable=self.saved_result_basis_var,
            values=(AUTO_RESULT_BASIS, BUILDER_RESULT_BASIS, *WALL_EDGE_RESULT_BASES),
            state="readonly", width=36).pack(side="left", padx=4)
        ttk.Button(result_toolbar, text="Load selected setup plots",
                   command=self._view_saved_case).pack(side="left", padx=4)
        ttk.Button(result_toolbar, text="Select support nodes / plot saved Rz",
                   command=self._select_reaction_nodes).pack(side="left", padx=4)
        self.gravity_plot_identity = tk.StringVar(
            value="Choose 32 / 76 / 97 and load a completed case. "
                  "Different support sets are NOT equivalent physical boundary conditions.")
        ttk.Label(self.plot_tab, textvariable=self.gravity_plot_identity,
                  foreground="#9a3412", wraplength=1080).pack(fill="x", padx=8)
        self.plot_canvas_frame = ttk.Frame(self.plot_tab)
        self.plot_canvas_frame.pack(fill="both", expand=True)
        self.storey_tab = ttk.Frame(self.nb); self.nb.add(self.storey_tab,text="Storey load breakdown")
        ttk.Button(self.storey_tab,text="Load / refresh storey ledger",command=self._show_storey_loads).pack(anchor="w")
        ttk.Button(self.storey_tab,text="Plot classified loads / filter source detail",command=lambda:__import__('OpenSees_Gravity_Source_Review_V133').launch(self.win,Path(self.model_var.get()).parent)).pack(anchor="w")
        self.storey_note=tk.StringVar(value="Rebuild the model with V131 to generate the classified load ledger.")
        ttk.Label(self.storey_tab,textvariable=self.storey_note,wraplength=1000).pack(anchor="w")
        grid=ttk.Frame(self.storey_tab);grid.pack(fill="both",expand=True)
        self.storey_tree=ttk.Treeview(grid,show="headings")
        sx=ttk.Scrollbar(grid,orient="horizontal",command=self.storey_tree.xview);sy=ttk.Scrollbar(grid,orient="vertical",command=self.storey_tree.yview)
        self.storey_tree.configure(xscrollcommand=sx.set,yscrollcommand=sy.set)
        grid.rowconfigure(0,weight=1);grid.columnconfigure(0,weight=1)
        self.storey_tree.grid(row=0,column=0,sticky="nsew");sy.grid(row=0,column=1,sticky="ns");sx.grid(row=1,column=0,sticky="ew")
        self.log_tab = ttk.Frame(self.nb); self.nb.add(self.log_tab, text="Run log")
        log_tools=ttk.Frame(self.log_tab);log_tools.pack(fill="x",padx=5,pady=3)
        ttk.Button(log_tools,text="Copy entire log",command=lambda:(
            self.win.clipboard_clear(),
            self.win.clipboard_append(self.log.get("1.0","end-1c")))).pack(side="left",padx=3)
        ttk.Button(log_tools,text="Scroll to start",command=lambda:self.log.yview_moveto(0)).pack(side="left",padx=3)
        ttk.Button(log_tools,text="Scroll to latest",command=lambda:self.log.yview_moveto(1)).pack(side="left",padx=3)
        log_frame=ttk.Frame(self.log_tab);log_frame.pack(fill="both",expand=True,padx=5,pady=(0,5))
        log_frame.columnconfigure(0,weight=1)
        log_frame.rowconfigure(0,weight=1)
        self.log=tk.Text(log_frame,wrap="none",height=16,undo=False)
        log_y=ttk.Scrollbar(log_frame,orient="vertical",command=self.log.yview)
        log_x=ttk.Scrollbar(log_frame,orient="horizontal",command=self.log.xview)
        self.log.configure(yscrollcommand=log_y.set,xscrollcommand=log_x.set)
        self.log.grid(row=0,column=0,sticky="nsew")
        log_y.grid(row=0,column=1,sticky="ns")
        log_x.grid(row=1,column=0,sticky="ew")
        self._canvas = None

    def _show_storey_loads(self):
        path=Path(self.model_var.get()).parent/'Gravity_Storey_Load_Breakdown_V131.json'
        if not path.is_file():
            self.storey_note.set('No V131 ledger found. Rebuild this export with V131; no inferred breakdown is shown.');return
        data=json.loads(path.read_text(encoding='utf-8-sig'));rows=data['rows']
        for item in self.storey_tree.get_children():self.storey_tree.delete(item)
        if rows:
            columns=list(rows[0]);self.storey_tree.configure(columns=columns)
            for col in columns:self.storey_tree.heading(col,text=col);self.storey_tree.column(col,width=150,stretch=False)
            for row in rows:self.storey_tree.insert('', 'end',values=[f'{v:,.3f}' if isinstance(v,(float,int)) else v for v in row.values()])
        self.storey_note.set(data['convention']+' Applied total: '+f"{data['total_applied_kN']:,.3f} kN. CSV, source-detail JSON and Excel are beside the model.")

    @staticmethod
    def _path_row(parent, label, variable, command):
        row = ttk.Frame(parent); row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, width=34).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True, padx=5)
        ttk.Button(row, text="Browse…", command=command).pack(side="left")

    def _refresh_case_reaction(self):
        """Only display a valid, previously solved case-specific support reaction.

        References:
            [REF docs/source/components/gravity/reaction_case_registry.py.md]
        """
        self.solved_reaction_var.set("Checking saved case…")
        self.solved_reaction_status_var.set(
            "Verifying 32/76/97 selection, model fingerprint and exact saved solver evidence")
        try:
            from components.gravity.reaction_case_registry import current_case_diagnostic
            raw_model=self.model_var.get().strip()
            raw_root=self.output_var.get().strip()
            if not raw_model or not raw_root:
                self.solved_reaction_var.set("Select model and results")
                self.solved_reaction_status_var.set(
                    "Select current model and its source-owned gravity result folder")
                return
            root, model, basis = self._saved_case_source()
            if not model.is_file():
                self.solved_reaction_var.set("Model not found")
                self.solved_reaction_status_var.set(
                    "Current OpenSees source model is missing or still loading")
                return
            scenario=self._selected_wall_support_strategy()
            profile=self.gravity_profile_var.get()
            expected=None
            if scenario=="ETABS_NONZERO_REACTION_DIAGNOSTIC":
                from components.gravity.etabs_reaction_support_filter import PROJECT_PRIMARY_32
                # Use only the predefined 32 until source-table filtering has
                # explicitly verified a different support selection.
                expected=PROJECT_PRIMARY_32
                verified_source=self.reaction_support_verification_var.get()
                if basis not in WALL_EDGE_RESULT_BASES and verified_source.startswith("SCREENING:"):
                    tags=self.reaction_support_var.get().strip()
                    if tags:
                        expected=[int(x.strip()) for x in tags.split(",") if x.strip()]
            elif scenario=="ETABS_SOURCE_SUPPORTS":
                tags=self.position_support_var.get().strip()
                if tags:
                    expected=[int(x.strip()) for x in tags.split(",") if x.strip()]
            audit=current_case_diagnostic(root,model,scenario=scenario,
                profile=profile,expected_support_tags=expected)
            record=audit["result"]
            if record is None:
                kind=audit["status"]
                if kind in ("CASE_NOT_INDEXED","NO_CASE_INDEX"):
                    self.solved_reaction_var.set("No indexed run")
                else:
                    self.solved_reaction_var.set("Saved result unavailable")
                self.solved_reaction_status_var.set(
                    kind+": "+audit["reason"])
                return
            self.solved_reaction_var.set(f"{record['summed_reaction_kN']:.6f}")
            self.solved_reaction_status_var.set(
                f"{record['support_count']} solved supports | "
                f"{basis} | "
                f"equilibrium difference {record['equilibrium_error_percent']:.6g}% | "
                f"{'CHECK EQUILIBRIUM' if not record['balance_pass'] else 'numerical equilibrium OK'} | "
                f"NOT ETABS VALIDATED")
        except (OSError,KeyError,ValueError,TypeError) as error:
            self.solved_reaction_var.set("Saved result unavailable")
            self.solved_reaction_status_var.set("Reaction unavailable: "+str(error))

    def _inputs(self, support_policy=None):
        model = Path(self.model_var.get()).expanduser().resolve()
        report_path = model.parent / 'OpenSees_Complete_Export_Report_V118.json'
        if model.name.startswith('OpenSees_Complete_') and report_path.is_file():
            errors = json.loads(report_path.read_text(encoding='utf-8-sig')).get('assembly_errors', [])
            if errors: raise ValueError('Model assembly blocked: ' + '; '.join(errors) + '. Rebuild with the latest exporter. Manual support inputs cannot repair assembly.')
        from components.gravity.output_ownership import model_workspace
        output_choice=self.output_var.get().strip()
        if not output_choice and not self._output_is_automatic:
            raise ValueError("Explicit gravity output directory is empty")
        # Selected export root or a legacy/wrong in-project stage must never
        # receive fresh gravity solver files. Explicit external overrides remain.
        out=model_workspace(model, selected=(output_choice
                                            if not self._output_is_automatic else None))
        self.output_var.set(str(out))
        py = Path(self.python_var.get()).expanduser().resolve()
        if not model.is_file(): raise ValueError("Select an existing generated OpenSees model script.")
        if not py.is_file(): raise ValueError("Select a valid Python executable with OpenSeesPy installed.")
        if not out.exists(): out.mkdir(parents=True, exist_ok=True)
        try:
            supports = [int(x.strip()) for x in self.support_var.get().replace(";", ",").split(",") if x.strip()]
            total = float(self.load_var.get()); steps = int(self.steps_var.get())
        except ValueError as exc: raise ValueError("Enter comma-separated integer support tags, a numeric load in kN, and an integer step count.") from exc
        if not supports or total <= 0 or steps < 1: raise ValueError("Support tags, positive applied load and at least one load step are required.")
        if len(set(supports)) != len(supports): raise ValueError("Support node tags contain duplicates; each support must appear once.")
        # Source model and original ETABS table are authoritative; never permit
        # stale manual support editing to silently change the structural model.
        import json as _json
        assembled=_json.loads((model.parent/"OpenSees_Complete_Model_Data_V118.json").read_text(encoding="utf-8-sig"))
        original=sorted(int(tag) for tag,flags in assembled["supports"].items() if flags[2])
        policy=support_policy or self._selected_wall_support_strategy()
        if policy=="ETABS_NONZERO_REACTION_DIAGNOSTIC":
            if self.gravity_profile_var.get()!="GRAVITY_1.0D_1.0L":
                raise ValueError("Nonzero reaction diagnostic must use full 1D+1L")
            from components.gravity.etabs_reaction_support_filter import classify_supports
            table=self.etabs_full_table_var.get().strip()
            selected,_audit=classify_supports(
                table,model.parent/"OpenSees_Element_Connectivity.json",assembled["supports"])
            expected_supports=sorted(map(int,selected))
        else:
            expected_supports=original
        if support_policy=="ETABS_SOURCE_SUPPORTS":
            # The independent dual 76/97 run must not inherit the main
            # 32-node selection or demand an ETABS table that it does not use.
            supports=expected_supports
        elif sorted(supports)!=expected_supports:
            raise ValueError("Displayed supports do not match authoritative selected scenario. Click Read BOTH support lists; no manual unreviewed fixity changes.")
        # Recalculate before every run; reject stale manually entered totals.
        expected, context, _ = self._selected_gravity_evidence(model)
        if abs(total-expected)>max(0.01,abs(expected)*1e-7):
            raise ValueError("Displayed total differs from source-derived "+context['profile']+
                             " load: expected "+str(expected)+" kN, entered "+str(total)+
                             " kN. Refresh the selected model and its gravity inputs.")
        return model, out, py, supports, expected, steps

    def _run_verified_edge_meshes(self, *, browse=False):
        """Run the regular Module 17 static solver on selected verified mesh inputs."""
        if self._gravity_busy:
            return
        from zipfile import BadZipFile
        from components.gravity.native_edges import (
            PROJECT_INPUTS, REFERENCE_NAME, MESH_SIZES, discover_project_inputs,
            missing_project_inputs, validate_project_inputs,
        )
        from components.gravity.output_ownership import section
        from components.inputs.output_layout import export_root_for

        selected_model = self.model_var.get().strip()
        try:
            if not selected_model or not Path(selected_model).is_file():
                raise ValueError("Select a generated gravity model from the current ETABS export")
            project = export_root_for(Path(selected_model).parent)
            inputs = project / PROJECT_INPUTS
            bound = None if browse else discover_project_inputs(project)
            recover = False
            if bound is not None:
                packages, reference = bound
            else:
                missing = missing_project_inputs(project)
                if missing:
                    messagebox.showwarning(
                        "Missing verified wall-edge inputs",
                        "Expected directory:\n" + str(inputs) + "\n\nMissing:\n"
                        + "\n".join(path.name for path in missing)
                        + "\n\nSelect existing reviewed archives (historical names are allowed) "
                        "and their matching ETABS reference. A complete three-mesh selection "
                        "will be recovered to this project without overwriting differing files. "
                        "Ordinary gravity evidence ZIPs and unreviewed meshes cannot replace these inputs.",
                        parent=self.win)
                initial = {"initialdir": str(inputs if inputs.is_dir() else project)}
                packages = filedialog.askopenfilenames(
                    parent=self.win, title="Select the verified wall-edge input archives",
                    filetypes=[("Verified gravity input archives", "*.zip")], **initial)
                if not packages:
                    return
                if (inputs / REFERENCE_NAME).is_file():
                    initial["initialfile"] = REFERENCE_NAME
                reference = filedialog.askopenfilename(
                    parent=self.win, title="Select the native ETABS 1. DL + LL gravity reference",
                    filetypes=[("ETABS gravity reference", "*.json")], **initial)
                if not reference:
                    return
                sizes = validate_project_inputs(project, packages, reference)
                recover = bool(missing) and set(sizes) == set(MESH_SIZES)
            destination = self._edge_workspace(project)
            if destination is None:
                raise ValueError("Set the gravity output folder before launching wall-edge meshes")
            root = _runtime_repo_root()
            log_path = section(destination, "LOGS", create=True) / (
                datetime.now().strftime("Wall_Edge_Gravity_%Y%m%d_%H%M%S_%f.log"))
        except (OSError, ValueError, KeyError, TypeError, BadZipFile) as exc:
            messagebox.showerror("Wall-edge gravity inputs", str(exc), parent=self.win)
            return
        command = [self.python_var.get(), str(root / "17_GRAVITY.py"),
                   "--etabs-reference", str(reference), "--output-root", str(destination),
                   "--project-root", str(project)]
        if recover:
            command.append("--recover-inputs")
        for path in packages:
            command.extend(("--verified-edge-input", str(path)))
        self._gravity_busy = True
        self.run_button.configure(state="disabled")
        self.batch_run_button.configure(state="disabled")
        self._set_gravity_operation("RUNNING", "Verified wall-edge gravity | " + str(log_path))
        self.status_var.set(f"Running {len(packages)} verified mesh input(s) against ETABS 1. DL + LL")

        def worker():
            cases = []
            try:
                with operation_timing(destination, "Verified wall-edge gravity solver and comparison") as operation:
                    with log_path.open("xb") as stream:
                        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
                        process = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT, env=env)
                    success = process.returncode == 0
                    if not success:
                        operation.finish("failed", error=f"Solver exited {process.returncode}; log: {log_path}")
                    message = str(log_path)
                    if success:
                        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
                        batch = Path(lines[-1].strip()).resolve() if lines else log_path
                        if (batch.parent != section(destination, "COMPARISONS")
                                or not batch.name.startswith("Native_Edge_Gravity_") or batch.suffix != ".json"):
                            raise ValueError("Verified wall-edge result summary is missing from " + str(log_path))
                        cases = json.loads(batch.read_text(encoding="utf-8"))
                        peaks = ", ".join(f"MESH_{case['mesh_subdivisions']:02}: "
                                          f"{case['max_joint_difference_kN']:.3f} kN" for case in cases)
                        message = "Maximum joint differences | " + peaks + " | " + str(batch)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                success = False
                message = str(exc)

            def finished():
                self._gravity_busy = False
                self.run_button.configure(state="normal")
                self.batch_run_button.configure(state="normal")
                if (success and cases and self.model_var.get().strip() == selected_model
                        and self._edge_workspace(project) == destination):
                    self.wall_support_strategy_var.set("32 physical foundation supports (primary)")
                    self.gravity_profile_var.set("GRAVITY_1.0D_1.0L")
                    self.saved_result_basis_var.set(f"Verified wall edge MESH_{cases[0]['mesh_subdivisions']:02}")
                self._set_gravity_operation("FINISHED" if success else "BLOCKED", message)
                self.status_var.set(("Wall-edge gravity comparison saved | " if success else
                                     "Wall-edge gravity interrupted | ") + message)
            self.win.after(0, finished)

        threading.Thread(target=worker, daemon=True).start()

    def _run_direct_opensees(self):
        """Section A: start the ETABS-free gravity solve on a worker thread; never touches the ETABS comparison state."""
        if self._gravity_busy:
            messagebox.showwarning("Gravity busy", "Wait until RUNNING changes to FINISHED/BLOCKED.", parent=self.win)
            return
        try:
            model = Path(self.model_var.get()).expanduser().resolve()
            py = Path(self.python_var.get()).expanduser().resolve()
            if not py.is_file():
                raise ValueError("Select a valid Python executable with OpenSeesPy installed.")
            steps = int(self.steps_var.get())
            from components.gravity.direct_opensees import prepare_direct_gravity
            prepare_direct_gravity(model, support_case=self.direct_case_var.get(), profile=self.gravity_profile_var.get())
            selected = None if self._output_is_automatic else (self.output_var.get().strip() or None)
            from components.gravity.output_ownership import model_workspace
            out = model_workspace(model, selected=selected)
        except Exception as exc:
            messagebox.showerror("Direct OpenSees gravity inputs", str(exc), parent=self.win); return
        self._gravity_busy = True
        self.direct_run_button.configure(state="disabled")
        self.run_button.configure(state="disabled")
        self.direct_status_var.set("RUNNING direct OpenSees gravity | " + self.direct_case_var.get())
        case, profile = self.direct_case_var.get(), self.gravity_profile_var.get()

        def work():
            try:
                from components.gravity.direct_opensees import run_direct_gravity
                studio_binding = self._gravity_studio_binding(model)
                summary = run_direct_gravity(model, python_exe=py, support_case=case, profile=profile, steps=steps, output_root=out)
                self._link_gravity_result(model, studio_binding, profile, case, summary.get("ok"),
                                          (summary["result_json"], summary["log"],
                                           Path(summary["case_folder"]) / "Direct_OpenSees_Gravity_Summary.json"))
                self.win.after(0, lambda: self._direct_finished(summary, None))
            except Exception as exc:
                self.win.after(0, lambda e=str(exc): self._direct_finished(None, e))
        threading.Thread(target=work, daemon=True).start()

    def _direct_finished(self, summary, error):
        self._gravity_busy = False
        self.direct_run_button.configure(state="normal")
        self.run_button.configure(state="normal")
        if error or not summary or not summary.get("ok"):
            msg = error or (summary or {}).get("error") or "Direct run failed"
            self.direct_status_var.set("BLOCKED: " + str(msg)[:300])
            messagebox.showerror("Direct OpenSees gravity", str(msg), parent=self.win); return
        self.direct_status_var.set(
            f"FINISHED {summary['support_case']} | reaction {summary['total_vertical_reaction_kN']:.3f} kN vs load "
            f"{summary['applied_downward_load_kN']:.3f} kN | {summary['input_identity']['label']} | {summary['case_folder']}")
        self.log.insert("end", json.dumps(summary, indent=2) + "\n")

    def run(self):
        if self._gravity_busy:
            messagebox.showwarning("Gravity busy","Wait until RUNNING changes to FINISHED/BLOCKED.",parent=self.win)
            return
        try: model, out, py, supports, total, steps = self._inputs()
        except Exception as exc:
            messagebox.showerror("Gravity inputs need review", str(exc), parent=self.win); return
        source_cfg=model.parent/"OpenSees_Complete_Model_Config_V118.json"
        if source_cfg.is_file():
            cfg=json.loads(source_cfg.read_text(encoding="utf-8-sig"))
            if cfg.get("etabs_beam_weight_policy")!="ETABS_BEAM_CLEAR_LENGTH":
                self._gravity_action_log("AUTO_REBUILD_REQUIRED",
                    "Gross-beam source rejected; resolving original native assignment workbook before gravity.")
                self._rebuild_verified_clear_beam(auto=True)
                return
            proof=model.parent/"ETABS_Native_Assignment_Gravity_Quantity_Audit.json"
            if not proof.is_file():
                self._set_gravity_operation("BLOCKED","New source lacks native ETABS beam proof")
                messagebox.showerror("Missing native ETABS weight proof",
                    str(proof),parent=self.win)
                return
        if not self.coverage_confirmed.get():
            messagebox.showerror("Gravity load coverage not confirmed", "Review the generated model and verify the total downward load against the project load ledger. The code-derived line-load total may omit slab, wall, self-weight, FVD/BRB or other loads. Confirm coverage before running.", parent=self.win); return
        self.saved_result_basis_var.set(BUILDER_RESULT_BASIS)
        self._gravity_busy=True
        self.run_button.configure(state="disabled")
        self.batch_run_button.configure(state="disabled")
        self._set_gravity_operation("RUNNING",self.gravity_profile_var.get()+" | "+self._selected_wall_support_strategy())
        self.status_var.set("RUNNING | "+self.gravity_profile_var.get()+" | "+self._selected_wall_support_strategy())
        self.log.delete("1.0", "end")
        self._gravity_action_log("GRAVITY_START","Selected model: "+str(model))
        self._gravity_action_log("GRAVITY_SUPPORTS","Wall base strategy="+self._selected_wall_support_strategy())
        self._gravity_action_log("GRAVITY_SETTINGS",f"Profile={self.gravity_profile_var.get()} | "
            f"Downward load={total:.6f} kN | supports={len(supports)} | steps={steps}")
        from components.gravity.output_ownership import index_path, uploads_parent, section
        self._gravity_action_log("GRAVITY_OUTPUT","Common output root: "+str(out)+" | case index: "+str(index_path(out,"Gravity_Output_Index.txt")))
        self._gravity_action_log("GRAVITY_UPLOAD_DESTINATION",
            str(uploads_parent(out)))
        self._gravity_action_log("GRAVITY_GUI_LOG",
            str(section(out,"LOGS")/"Gravity_GUI_Actions.log"))
        self.log.insert("end",f"Support tags: {supports}\n")
        self.win.update_idletasks()
        studio_binding = self._gravity_studio_binding(model)
        from components.gravity.output_ownership import case_directory
        # Fresh, collision-safe folder for EVERY independent 32/76/97 run.
        # No new files go at workspace root or overwrite another strategy.
        out=case_directory(out,self._selected_wall_support_strategy(),
            self.gravity_profile_var.get(),
            datetime.now().strftime("%Y%m%d_%H%M%S_%f"),create=True)
        self._gravity_action_log("GRAVITY_IMMUTABLE_SOLVER_CASE",str(out))
        self._gravity_action_log("GRAVITY_CASE_OUTPUT",str(out))
        result_path = out / "Gravity_Result_V110.json"
        runner_path = out / "Gravity_Run_V110.py"
        log_path = out / "Gravity_Run_V110.log"
        runner_path.write_text(_runner_source(model, result_path, supports, total, steps, self.gravity_profile_var.get()), encoding="utf-8")
        # Pin the actual selected ETABS source at launch. Background work
        # must never read a newly selected GUI source from another model.
        source_etabs_table=self.etabs_full_table_var.get().strip()
        thread = threading.Thread(target=self._worker,
            args=(py, runner_path, result_path, log_path, out,
                  self.gravity_profile_var.get(),
                  self._selected_wall_support_strategy(),source_etabs_table, model, studio_binding),
            daemon=True)
        thread.start()

    def _gravity_studio_binding(self, model):
        from components.inputs.output_contract import assembled_builder_fingerprints

        try:
            return assembled_builder_fingerprints(model, "gravity_model_script")
        except (OSError, ValueError, TypeError, AttributeError):
            return None

    def _link_gravity_result(self, model, binding, profile, strategy, ok, files):
        from components.inputs.output_contract import record_gui_analysis_outputs

        if not binding:
            return
        try:
            if self._gravity_studio_binding(model) != binding:
                raise ValueError("Gravity builder or assembly changed during the solver run")
            from components.gravity.runner_source import gravity_result_files
            files = gravity_result_files(files)
            record_gui_analysis_outputs(
                model.parent, "GRAVITY", f"{profile}_{strategy}", "AS_CONFIGURED",
                model_sha256=binding["model_sha256"],
                status="COMPLETED_SOLVER_ONLY" if ok else "FAILED", files=files,
            )
        except (OSError, ValueError, TypeError, AttributeError) as error:
            self.win.after(0, self._gravity_action_log, "STUDIO_RESULT_LINK", str(error))

    def _selected_wall_support_strategy(self):
        """Convert visible gravity strategy label to stable legacy solver ID.

        References:
            [REF docs/review/GRAVITY_ETABS_COMPARISON.md]
        """
        return {
            "32 nonzero-reaction nodes (diagnostic)": "ETABS_NONZERO_REACTION_DIAGNOSTIC",
            "32 physical foundation supports (primary)": "ETABS_NONZERO_REACTION_DIAGNOSTIC",
            "76 source-restraint points (diagnostic)": "ETABS_SOURCE_SUPPORTS",
            "97 wall-base idealization (diagnostic)": "CONTINUOUS_WALL_BASE_FIXED",
            "Primary ETABS-matched set (32 nodes)": "ETABS_NONZERO_REACTION_DIAGNOSTIC",
            "ETABS Reaction Validation": "ETABS_NONZERO_REACTION_DIAGNOSTIC",
            "ETABS Reaction Validation (32 nodes)": "ETABS_NONZERO_REACTION_DIAGNOSTIC",
            "76 source-restraint points (diagnostic)": "ETABS_SOURCE_SUPPORTS",
            "ETABS Node Position (76 nodes)": "ETABS_SOURCE_SUPPORTS",
            "ETABS Node Position / Continuous": "ETABS_SOURCE_SUPPORTS",
            "97 wall-base idealization (diagnostic)": "CONTINUOUS_WALL_BASE_FIXED",
            "Continuous Wall Base (97 nodes)": "CONTINUOUS_WALL_BASE_FIXED",
            "Continuous Wall Base (97)": "CONTINUOUS_WALL_BASE_FIXED",
            "ETABS_SOURCE_SUPPORTS": "ETABS_SOURCE_SUPPORTS",
            "CONTINUOUS_WALL_BASE_FIXED": "CONTINUOUS_WALL_BASE_FIXED",
        }[self.wall_support_strategy_var.get()]

    def run_both_wall_supports(self):
        """Run both gravity boundary-condition strategies in isolated output folders.

        This is a full-gravity support sensitivity test only; seismic mass and
        the exported model config are not modified.

        References:
            [REF components/gravity/support_scenarios.py compare_wall_support_gravity]
        """
        try:
            model,out,py,supports,total,steps=self._inputs(support_policy="ETABS_SOURCE_SUPPORTS")
            if self.gravity_profile_var.get()!="GRAVITY_1.0D_1.0L":
                raise ValueError("Both wall-base strategy runs require full 1.0D+1.0L gravity")
            if not self.coverage_confirmed.get():
                raise ValueError("Confirm gravity load coverage before either run")
            if not messagebox.askyesno("Run two gravity wall-base strategies",
                 "Run the same full-gravity load twice with different wall-base "
                 "restraints?\n\n"
                 "1) ETABS Node Position (original 76 supports)\n"
                 "2) Continuous Wall Base (97 supports)\n\n"
                 "The primary mapped 32-node case is RUN individually; ETABS force distribution equivalence remains unverified.\n\n"
                 "The second case is a foundation boundary-condition sensitivity "
                 "study, NOT a validated raft/soil model. Existing results are "
                 "not overwritten.",parent=self.win):
                return
            stamp=datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            from components.gravity.output_ownership import dual_runs_parent
            root=dual_runs_parent(out)/stamp
            if root.exists():raise FileExistsError(str(root))
            root.mkdir(parents=True)
            scenarios=("ETABS_SOURCE_SUPPORTS","CONTINUOUS_WALL_BASE_FIXED")
            for mode in scenarios:(root/mode).mkdir()
            self.run_button.configure(state="disabled")
            self.batch_run_button.configure(state="disabled")
            self.status_var.set("Running two independent wall-base gravity cases…")
            self.nb.select(self.log_tab)
            self._gravity_action_log("DUAL_GRAVITY_START",
                "Two gravity strategies; same full gravity="+str(total)+" kN; folder="+str(root))
            task=threading.Thread(
                target=self._both_wall_support_worker,
                args=(model,root,py,supports,total,steps,scenarios),daemon=True)
            task.start()
        except Exception as exc:
            messagebox.showerror("Dual gravity input check",str(exc),parent=self.win)

    def _both_wall_support_worker(self,model,root,py,supports,total,steps,scenarios):
        """Run independent child processes; preserve per-case logs and results.

        References:
            [REF components/gravity/support_scenarios.py export_wall_support_comparison]
        """
        records={}
        for mode in scenarios:
            studio_binding = self._gravity_studio_binding(model)
            out=root/mode
            runner=out/"Gravity_Run_V110.py"
            result=out/"Gravity_Result_V110.json"
            log=out/"Gravity_Run_V110.log"
            runner.write_text(_runner_source(model,result,supports,total,steps,
                              "GRAVITY_1.0D_1.0L"),encoding="utf8")
            env=dict(os.environ)
            env.update(PYTHONIOENCODING="utf-8",PYTHONUTF8="1",
                       OPENSEES_GRAVITY_PROFILE="GRAVITY_1.0D_1.0L",
                       OPENSEES_GRAVITY_GUI_MODE="1",
                       OPENSEES_GRAVITY_WALL_SUPPORT_STRATEGY=mode)
            self.win.after(0,lambda mode=mode:self._gravity_action_log(
                "GRAVITY_CASE_START",mode+" | GRAVITY_1.0D_1.0L | "+str(root/mode)))
            self.win.after(0,lambda mode=mode:self.status_var.set("RUNNING | full gravity | "+mode))
            try:
                with operation_timing(out, "Gravity solver process"):
                    proc=subprocess.run([str(py),str(runner)],cwd=str(out),
                        capture_output=True,text=True,errors="replace",env=env,encoding="utf-8")
                    log.write_text(proc.stdout+
                        ("\n--- STDERR ---\n"+proc.stderr if proc.stderr else ""),encoding="utf8")
                    if proc.returncode:
                        raise RuntimeError(mode+" returned "+str(proc.returncode)+
                            ": "+proc.stderr[-1400:])
                    payload=json.loads(result.read_text(encoding="utf8"))
                    if not payload.get("ok"):
                        raise RuntimeError(mode+" failed: "+str(payload.get("error")))
                records[mode]=dict(payload=payload,out=str(out),error=None)
            except Exception as exc:
                records[mode]=dict(payload=None,out=str(out),error=str(exc))
                self._link_gravity_result(model, studio_binding, "GRAVITY_1.0D_1.0L", mode, False, (result, log))
                # Retain earlier successful run; do not claim dual completion.
                break
            self._link_gravity_result(model, studio_binding, "GRAVITY_1.0D_1.0L", mode, True, (result, log))
        self.win.after(0,lambda:self._finished_both_wall_supports(records,root,scenarios))

    def _finished_both_wall_supports(self,records,root,scenarios):
        """Generate both reports and a comparison on the GUI thread.

        References:
            [REF components/gravity/support_scenarios.py compare_wall_support_gravity]
        """
        self.run_button.configure(state="normal")
        self.batch_run_button.configure(state="normal")
        for mode,entry in records.items():
            self._gravity_action_log("DUAL_GRAVITY_RESULT",
                    mode+" | "+("PASS" if entry["payload"] else "FAIL: "+entry["error"]))
            self._gravity_action_log("DUAL_GRAVITY_SOLVER_LOG",
                str(Path(entry["out"])/"Gravity_Run_V110.log"))
            self._gravity_action_log("DUAL_GRAVITY_RESULT_PATH",
                str(Path(entry["out"])/"Gravity_Result_V110.json"))
        if any(mode not in records or records[mode]["payload"] is None for mode in scenarios):
            self.status_var.set("Dual gravity incomplete; inspect per-case run logs")
            messagebox.showerror("Dual gravity incomplete",
                "One of the two wall-base cases failed. Review the separately saved "
                "Gravity_Run_V110.log in "+str(root),parent=self.win)
            return
        try:
            from components.gravity.support_scenarios import (
                compare_wall_support_gravity,export_wall_support_comparison)
            first=records[scenarios[0]]["payload"]
            second=records[scenarios[1]]["payload"]
            comparison=compare_wall_support_gravity(first,second)
            from components.gravity.source_load_reconciliation import source_load_audit
            source_evidence_ok=True
            for mode in scenarios:
                case_payload=records[mode]["payload"]
                case_folder=Path(records[mode]["out"])
                self._make_outputs(case_payload,case_folder)
                try:
                    check=source_load_audit(Path(case_payload["model_script"]).parent,
                        case_payload["gravity_profile"],case_folder)
                    if check.get("status")!="SOURCE_LEDGER_RECONCILED_NOT_ETABS_VALIDATED":
                        raise ValueError("Source audit status="+str(check.get("status"))+
                            "; fresh ETABS export required")
                    applied=float(case_payload["report"]["applied_vertical_load_kN"])
                    if abs(check["applied_total_kN"]-applied)>max(.01,abs(applied)*1e-8):
                        raise ValueError("Source load total differs from actual gravity solver input")
                    self._gravity_action_log("DUAL_GRAVITY_SOURCE_LEDGER",
                        f"{mode} | {check['applied_total_kN']:.6f} kN | "
                        f"beam offset candidate {check['potential_beam_offset_reduction_kN']:.6f} kN | "
                        f"source audit={case_folder/'Gravity_Source_Components_Audit.xlsx'}")
                except Exception as issue:
                    source_evidence_ok=False
                    self._gravity_action_log("DUAL_GRAVITY_SOURCE_AUDIT_BLOCKED",
                        mode+" | "+str(issue))
            export_wall_support_comparison(comparison,root)
            from components.gravity.reaction_case_registry import register_case
            from components.gravity.output_ownership import workspace_for_dual_case_run
            immutable_owner=workspace_for_dual_case_run(root)
            for mode in scenarios:
                info=records[mode]
                case_path=Path(info["out"])/"Gravity_Result_V110.json"
                try:
                    verified=register_case(immutable_owner,case_path,
                        info["payload"]["model_script"],scenario=mode,
                        profile="GRAVITY_1.0D_1.0L")
                    self._gravity_action_log("SOLVED_CASE_REACTION",
                        f"{mode} | nodes={verified['support_count']} | "
                        f"Rz={verified['summed_reaction_kN']:.6f} kN | "
                        f"Applied={verified['applied_load_kN']:.6f} kN | "
                        f"error={verified['equilibrium_error_percent']:.6g}%")
                except Exception as register_error:
                    self._gravity_action_log("CASE_REACTION_REGISTRATION_FAILED",
                        mode+": "+str(register_error))
            # Solver worker must not read/write Tk variables from this thread.
            # The UI thread re-resolves the selected, source-hashed case.
            self.win.after(0,self._refresh_case_reaction)
            for mode in scenarios:
                case=root/mode
                self._gravity_action_log("DUAL_GRAVITY_RESULT_JSON_"+mode,
                    str(case/"Gravity_Result_V110.json"))
                self._gravity_action_log("DUAL_GRAVITY_SOLVER_LOG_"+mode,
                    str(case/"Gravity_Run_V110.log"))
                self._gravity_action_log("DUAL_GRAVITY_EXCEL_"+mode,
                    str(case/"Gravity_Results_V110.xlsx"))
            self._gravity_action_log("DUAL_GRAVITY_COMPARISON_EXCEL",
                str(root/"Gravity_Wall_Base_Strategy_Comparison.xlsx"))
            self._gravity_action_log("DUAL_GRAVITY_COMPARISON_CSV",
                str(root/"Gravity_Wall_Base_Nodal_Reaction_Differences.csv"))
            try:
                self._publish_gravity_evidence(
                    dual_run=root,single_run=root/"ETABS_SOURCE_SUPPORTS")
            except Exception as pack_exc:
                self._gravity_action_log("EVIDENCE_EXPORT_ERROR",
                    "Both gravity results saved; ZIP packaging failed: "+str(pack_exc))
            self._gravity_action_log("DUAL_GRAVITY_DONE",
                "GRAVITY_1.0D_1.0L | 76 + 97 supports completed | source audit="+
                ("RECONCILED" if source_evidence_ok else "BLOCKED")+
                " | ETABS validation not established | comparison="+str(root)+
                " | common index="+str(__import__("components.gravity.output_ownership",fromlist=["index_path"]).index_path(self.output_var.get(),"Gravity_Output_Index.txt")))
            self.status_var.set(("Two solvers PASS; source ledgers reconciled" if source_evidence_ok
                else "Two solvers PASS; at least one source ledger BLOCKED")
                +"; comparison: "+str(root))
            messagebox.showinfo("Two gravity conditions completed",
                "Same full gravity loads; separate support conditions.\n\n"
                "ETABS-source supports: "+
                str(comparison["summary"][0]["support_count"])+" nodes\n"
                "Continuous fixed wall base: "+
                str(comparison["summary"][1]["support_count"])+" nodes\n"
                "Difference in summed base reactions: "+
                f"{comparison['reaction_total_difference_kN']:.5f} kN\n\n"
                "This is a boundary-condition sensitivity analysis, not an "
                "independent validation of actual foundation restraint.\n\n"+
                str(root),parent=self.win)
        except Exception as exc:
            self._gravity_action_log("DUAL_GRAVITY_REPORT_ERROR",str(exc))
            self.status_var.set("Runs completed but comparison export failed")
            messagebox.showerror("Dual gravity export failed",str(exc),parent=self.win)

    def _worker(self, py, runner, result_path, log_path, out, profile,
                support_strategy="ETABS_SOURCE_SUPPORTS", source_etabs_table="",
                source_model=None, studio_binding=None):
        try:
            with operation_timing(out, "Gravity solver process") as operation:
                proc = subprocess.run([str(py), str(runner)], cwd=str(out), capture_output=True, text=True, errors="replace", env={**dict(__import__('os').environ),'PYTHONIOENCODING':'utf-8','PYTHONUTF8':'1','OPENSEES_GRAVITY_PROFILE':profile,
                    'OPENSEES_GRAVITY_GUI_MODE':'1',
                    'OPENSEES_GRAVITY_WALL_SUPPORT_STRATEGY':support_strategy,
                    'OPENSEES_GRAVITY_ETABS_TABLE':str(source_etabs_table) if support_strategy=='ETABS_NONZERO_REACTION_DIAGNOSTIC' else '',
                    'OPENSEES_GRAVITY_AUDIT_DIR':str(out) if support_strategy=='ETABS_NONZERO_REACTION_DIAGNOSTIC' else ''}, encoding='utf-8')
                combined = proc.stdout + ("\n--- STDERR ---\n" + proc.stderr if proc.stderr else "")
                log_path.write_text(combined, encoding="utf-8")
                if not result_path.exists():
                    payload = {"ok": False, "error": f"Runner exited {proc.returncode} without a result JSON."}
                else:
                    payload = json.loads(result_path.read_text(encoding="utf-8"))
                if proc.returncode != 0: payload["ok"] = False
                payload["_process_returncode"]=proc.returncode
                if not payload.get("ok"):
                    operation.finish("failed", error=payload.get("error") or
                                     f"Gravity process exited {proc.returncode}; inspect the solver log.")
            self._link_gravity_result(source_model, studio_binding, profile, support_strategy,
                                      payload.get("ok"), (result_path, log_path))
            self.win.after(0, lambda: self._finished(payload, combined, out))
        except Exception as exc:
            detail = traceback.format_exc()
            try: log_path.write_text(detail, encoding="utf-8")
            except Exception: pass
            self.win.after(0, lambda error=str(exc): self._finished({"ok": False, "error": error}, detail, out))

    def _finished(self, payload, log_text, out):
        self._gravity_busy=False
        self._set_gravity_operation(
            "FINISHED" if payload.get("ok") else "BLOCKED",
            "Solver completed; post-run engineering comparison pending" if payload.get("ok")
            else str(payload.get("error","Solver failure")))
        self.run_button.configure(state="normal")
        self.batch_run_button.configure(state="normal")
        self._gravity_action_log("GRAVITY_SOLVER","Full OpenSees console log follows")
        self.log.insert("end", "\n" + log_text + "\n")
        self.log.see("end")
        if not payload.get("ok"):
            self._gravity_action_log("GRAVITY_FAILED_SOLVER_LOG",str(out/"Gravity_Run_V110.log"))
            self._gravity_action_log("GRAVITY_FAILED_RESULT",str(out/"Gravity_Result_V110.json"))
            from components.gravity.output_ownership import section
            self._gravity_action_log("GRAVITY_GUI_LOG",
                                     str(section(self.output_var.get(),"LOGS")/"Gravity_GUI_Actions.log"))
            self.status_var.set("Gravity run failed — see the log for the failing step.")
            messagebox.showerror("Gravity analysis failed", payload.get("error", "Unknown error"), parent=self.win)
            self.nb.select(self.log_tab)
            return
        try:
            paths = self._make_outputs(payload, out)
        except Exception as exc:
            self.status_var.set("Analysis passed; report generation failed.")
            messagebox.showerror("Report generation failed", str(exc), parent=self.win)
            self.nb.select(self.log_tab)
            return
        # Independently reconcile ALL exported gravity source components.
        # A matching reaction sum is not proof that ETABS source loads match.
        source_audit_ok=False
        try:
            from components.gravity.source_load_reconciliation import source_load_audit
            native_total=None
            etabs_support_audit=out/"ETABS_Nonzero_Reaction_Support_Audit.json"
            if etabs_support_audit.is_file():
                native_total=float(json.loads(
                    etabs_support_audit.read_text(encoding="utf-8-sig"))[
                    "etabs_total_FZ_kN"])
            with operation_timing(out, "Gravity source-load reconciliation"):
                detailed=source_load_audit(Path(payload["model_script"]).parent,
                    payload["gravity_profile"],out,etabs_total_kN=native_total)
            # Each gravity run now owns its joint overlap evidence; do not
            # infer an ETABS weight rule from this geometry-only diagnostic.
            overlap=detailed.get("joint_overlap_run_evidence", {})
            self._gravity_action_log("GRAVITY_JOINT_OVERLAP_GATE",
                f"status={overlap.get('status', 'NOT_RECORDED')} | "
                f"potential={overlap.get('potential_overlap_kN')} kN | "
                f"applied correction={overlap.get('applied_gravity_correction_kN')} kN | "
                f"source SHA256={overlap.get('source_sha256')}")
            for evidence_path in overlap.get("files", []):
                self._gravity_action_log("GRAVITY_JOINT_OVERLAP_FILE", evidence_path)
            quantities=detailed.get("joint_weight_scenarios", {})
            self._gravity_action_log("GRAVITY_JOINT_WEIGHT_SCENARIOS",
                f"status={quantities.get('status', 'NOT_RECORDED')} | "
                f"geometric overlap={quantities.get('rcc_potential_overlap_kN')} kN | "
                f"beam end-zone candidate={quantities.get('beam_end_offset_candidate_kN')} kN | "
                "these are mutually EXCLUSIVE hypotheses; NO automatic correction")
            for item in quantities.get("files", []):
                self._gravity_action_log("GRAVITY_JOINT_WEIGHT_FILE", item)
            native=detailed.get("etabs_native_assignment_evidence",{})
            self._gravity_action_log("ETABS_NATIVE_BEAM_QUANTITY_GATE",
                f"status={native.get('status','NOT_AVAILABLE')} | "
                f"native beam count={native.get('native_beam_objects')} | "
                f"native structural weights={native.get('native_material_weights_kN')} | "
                f"file={native.get('file')} | original workbook hash={native.get('source_workbook_sha256')}")
            if detailed.get("status")!="SOURCE_LEDGER_RECONCILED_NOT_ETABS_VALIDATED":
                raise ValueError("Source audit status="+str(detailed.get("status"))+
                    "; rebuild from native ETABS export before claiming single-count validation")
            independent=float(detailed["applied_total_kN"])
            applied=float(payload["report"]["applied_vertical_load_kN"])
            if abs(independent-applied)>max(.01,abs(applied)*1e-8):
                raise ValueError(
                    f"Source applied load {independent:.6f} kN disagrees with solver "
                    f"input {applied:.6f} kN. Gravity source validation is BLOCKED.")
            source_audit_ok=True
            self._gravity_action_log("GRAVITY_SOURCE_COMPONENTS",
                f"source total={independent:.6f} kN | "
                f"beam policy={detailed['beam_weight_policy']} | "
                f"potential beam end-offset weight={detailed['potential_beam_offset_reduction_kN']:.6f} kN")
            if native_total is not None:
                self._gravity_action_log("ETABS_GLOBAL_GRAVITY_GAP",
                    f"ETABS={native_total:.6f} kN | OpenSees={independent:.6f} kN | "
                    f"difference={independent-native_total:.6f} kN | "
                    f"hypothetical after verified beam offset={detailed['post_offset_total_hypothesis_kN']:.6f} kN "
                    "(hypothesis only; source ETABS beam-weight proof required)")
            for suffix in ("json","xlsx"):
                self._gravity_action_log("GRAVITY_SOURCE_AUDIT_FILE",
                    str(out/("Gravity_Source_Components_Audit."+suffix)))
            for name in ("Gravity_Source_Components_Detail.csv",
                         "Gravity_Source_Components_Totals.csv"):
                self._gravity_action_log("GRAVITY_SOURCE_AUDIT_FILE",str(out/name))
        except Exception as source_exc:
            self._gravity_action_log("GRAVITY_SOURCE_AUDIT_BLOCKED",
                str(source_exc)+" | model reaction equilibrium is NOT source load validation")
            self.status_var.set("Gravity solved but complete source load audit is BLOCKED")
        # Save only a solved, internally consistent set of support reactions.
        try:
            from components.gravity.reaction_case_registry import register_case
            scenario=payload["wall_support_strategy"]
            from components.gravity.output_ownership import workspace_for_solver_case_run
            registry_root=workspace_for_solver_case_run(out)
            verified=register_case(registry_root,out/"Gravity_Result_V110.json",
                payload["model_script"],scenario=scenario,
                profile=payload["gravity_profile"])
            self._gravity_action_log("SOLVED_CASE_REACTION",
                f"{scenario} | nodes={verified['support_count']} | "
                f"Rz={verified['summed_reaction_kN']:.6f} kN | "
                f"Applied={verified['applied_load_kN']:.6f} kN | "
                f"error={verified['equilibrium_error_percent']:.6g}% | "
                f"registry={registry_root}")
        except Exception as registry_error:
            self._gravity_action_log("CASE_REACTION_REGISTRATION_FAILED",
                str(registry_error))
        self._refresh_case_reaction()
        primary32_summary=None
        if payload.get("wall_support_strategy")=="ETABS_NONZERO_REACTION_DIAGNOSTIC":
            try:
                from components.gravity.etabs_reaction_support_filter import export_primary_32_comparison
                summary=export_primary_32_comparison(
                    payload,out/"ETABS_Nonzero_Reaction_Support_Audit.json",out)
                primary32_summary=summary
                self._gravity_action_log("PRIMARY_32_REACTION_COMPARISON",
                    f"ETABS={summary['etabs_total_FZ_kN']:.6f} kN; "
                    f"OpenSees={summary['opensees_total_FZ_kN']:.6f} kN; "
                    f"delta={summary['global_difference_kN']:.6f} kN; "
                    f"worst node={summary['worst_node']}; "
                    f"status={summary['numerical_agreement']} / "
                    f"{summary['structural_validation']}")
                for ext in ("xlsx","csv","json"):
                    self._gravity_action_log("PRIMARY_32_REACTION_OUTPUT",
                        str(out/("Primary_32_ETABS_OpenSees_Reactions."+ext)))
            except Exception as comparison_exc:
                self._gravity_action_log("PRIMARY_32_COMPARISON_FAILED",str(comparison_exc))
                messagebox.showerror("Gravity solved, comparison not validated",
                    "Gravity solver passed but node-by-node comparison failed: "+
                    str(comparison_exc),parent=self.win)
                self.nb.select(self.log_tab)
                return
        rep = payload["report"]
        self._gravity_action_log("GRAVITY_EQUILIBRIUM",str({
           "applied_vertical_kN":rep.get("applied_vertical_load_kN"),
           "support_reaction_kN":rep.get("support_vertical_reaction_kN"),
           "equilibrium_error_percent":rep.get("equilibrium_error_percent"),
           "max_downward_uz_m":rep.get("max_downward_uz_m"),
           "frozen":rep.get("frozen"),
           "elapsed_seconds":rep.get("elapsed_seconds")}))
        self._gravity_action_log("GRAVITY_EXPORT","Generated gravity result report and workbook/plots in "+str(out))
        for filename in ("Gravity_Result_V110.json","Gravity_Run_V110.log","Gravity_Results_V110.xlsx"):
            self._gravity_action_log("GRAVITY_OUTPUT_FILE",str(out/filename))
        for path in paths:
            if Path(path).is_file() and Path(path).name not in (
                "Gravity_Result_V110.json","Gravity_Run_V110.log","Gravity_Results_V110.xlsx"):
                self._gravity_action_log("GRAVITY_FIGURE_FILE",str(path))
        try:
            self._publish_gravity_evidence(single_run=out)
        except Exception as pack_exc:
            self._gravity_action_log("EVIDENCE_EXPORT_ERROR",
                "Gravity solver passed; upload ZIP failed: "+str(pack_exc))
        # Solver convergence is distinct from original ETABS engineering equivalence.
        if not source_audit_ok:
            final_state="BLOCKED"
            status_name="SOLVER COMPLETED; source ledger audit BLOCKED"
        elif primary32_summary and primary32_summary["numerical_agreement"]=="MISMATCH":
            final_state="MISMATCH"
            status_name=("SOLVER FINISHED; ETABS 32-support comparison MISMATCH | "
                         f"max pointwise residual={primary32_summary['worst_abs_node_difference_kN']:.3f} kN")
        else:
            final_state="FINISHED"
            status_name="SOLVER FINISHED; structural ETABS equivalence NOT CERTIFIED"
        basis = rep.get("stiffness_basis", "UNRECORDED")
        status_name += " | stiffness basis: " + basis
        self._set_gravity_operation(final_state,
            status_name+" | "+str(out))
        self.status_var.set(f"{status_name} | equilibrium error {rep['equilibrium_error_percent']:.4g}% | {rep['elapsed_seconds']:.2f} s | outputs saved in {out}")
        self.nb.select(self.plot_tab)
        self._gravity_action_log("GRAVITY_CASE_COMPLETED",
            f"{payload.get('wall_support_strategy')} | {payload.get('gravity_profile')} | solver converged | "
            f"source audit={'RECONCILED' if source_audit_ok else 'BLOCKED'} | ETABS validation not established | result={out} | "
            f"common index={__import__('components.gravity.output_ownership',fromlist=['index_path']).index_path(self.output_var.get(),'Gravity_Output_Index.txt')}")
        message=( "Gravity solver converged; equilibrium check passed; gravity frozen at time zero.\n\n"
            +("Source gravity ledger reconciled to solver input. ETABS equivalence NOT VALIDATED."
              if source_audit_ok else
              "WARNING: full exported source load audit blocked. Review GRAVITY_SOURCE_AUDIT_BLOCKED log.")
            +"\n\n"+status_name
            +("\n\nFor the corrected benchmark, use Run verified wall-edge gravity meshes."
              if basis == "LEGACY_GROSS_SHELL" and final_state == "MISMATCH" else "")
            +"\n\nWorkbooks, plots and source audit saved under:\n"+str(out))
        notify=messagebox.showwarning if final_state in ("BLOCKED","MISMATCH") else messagebox.showinfo
        notify("Gravity analysis result",message,parent=self.win)

    @timed_outputs('Gravity figure and workbook export','out')
    def _make_outputs(self, payload, out):
        import matplotlib
        matplotlib.use("TkAgg")
        import matplotlib.pyplot as plt
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from mpl_toolkits.mplot3d import Axes3D  # noqa: F401
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError as exc:
            raise RuntimeError("openpyxl is required to write the Excel workbook. Install it in the selected Python environment.") from exc
        from OpenSees_Research_UI_V123 import gravity_figures, embed_figures
        nodes=payload['nodes'];reactions=payload['reactions'];edges=payload['elements'];report=payload['report']
        local_forces=payload.get('local_forces',[])
        figures,figure_paths,scale=gravity_figures(payload,out)
        self.gravity_plot_identity.set(
            f"PLOTTED SOLVED CASE: {BUILDER_RESULT_BASIS} | {payload.get('wall_support_strategy')} | "
            f"supports={len(payload.get('reactions', []))} | "
            f"profile={payload.get('gravity_profile')} | stiffness={report.get('stiffness_basis', 'UNRECORDED')} | "
            f"output={out} | "
            "ETABS physical equivalence NOT certified")
        embed_figures(self.plot_canvas_frame,figures)
        xlsx = out / "Gravity_Results_V110.xlsx"
        wb = Workbook(); ws = wb.active; ws.title = "Summary"
        rows = [
            ["OpenSeesPy gravity analysis report", ""], ["Model script", payload["model_script"]],
            ["Steps", report["steps"]],
            ["Gravity load profile", payload.get("gravity_profile")],
            ["Wall-base support strategy",payload.get("wall_support_strategy")],
            ["Support count",len(payload.get("reactions",[]))],
            ["Additional fixed wall-base mesh nodes",len(payload.get("added_wall_support_tags",[]))],
            ["Added wall-base node tags",", ".join(map(str,payload.get("added_wall_support_tags",[])))],
            ["Applied downward load (kN)", report["applied_vertical_load_kN"]],
            ["Summed support vertical reactions (kN)", report["support_vertical_reaction_kN"]],
            ["Equilibrium error (%)", report["equilibrium_error_percent"]], ["Tolerance (%)", report["equilibrium_tolerance_percent"]],
            ["Gravity frozen at t=0", report["gravity_frozen"]], ["Elapsed time (s)", report["elapsed_seconds"]],
            ["Max downward Uz (m)", report["max_downward_vertical_displacement_m"]], ["Deformation plot scale", scale],
            ["Limitations", "Results only represent the loads and elements present in the selected script; audit omitted slabs, walls, devices, self-weight and mass."],
        ]
        for row in rows: ws.append(row)
        nd = wb.create_sheet("Node Displacements"); nd.append(["OpenSees node", "X (m)", "Y (m)", "Z (m)", "Ux (m)", "Uy (m)", "Uz (m)", "Rx (rad)", "Ry (rad)", "Rz (rad)"])
        for n in nodes: nd.append([n.get(k) for k in ("tag", "x_m", "y_m", "z_m", "ux_m", "uy_m", "uz_m", "rx_rad", "ry_rad", "rz_rad")])
        rr = wb.create_sheet("Support Reactions"); rr.append(["OpenSees support node", "Fx (kN)", "Fy (kN)", "Fz (kN)", "Mx (kNm)", "My (kNm)", "Mz (kNm)"])
        for r in reactions: rr.append([r.get(k) for k in ("node_tag","rx_kN","ry_kN","rz_kN","mx_kNm","my_kNm","mz_kNm")])
        ledger_path=Path(payload['model_script']).parent/'Gravity_Storey_Load_Breakdown_V131.json'
        if ledger_path.is_file():
            ledger=json.loads(ledger_path.read_text(encoding='utf-8-sig'))
            for title,items in [('Storey load breakdown',ledger['rows']),('Source load detail',ledger['details'])]:
                sheet=wb.create_sheet(title)
                if items:
                    sheet.append(list(items[0]))
                    for item in items:sheet.append(list(item.values()))
            wb.create_sheet('Storey allocation note').append([ledger['convention']])
            self._show_storey_loads()
        provenance=wb.create_sheet('Support ID provenance')
        provenance.append(['OpenSees NODE tag','ETABS point name','Source/generated','X (m)','Y (m)','Z (m)','Connected source objects'])
        model_dir=Path(payload['model_script']).parent
        topology_path=model_dir/'OpenSees_Element_Connectivity.json'
        data_path=model_dir/'OpenSees_Complete_Model_Data_V118.json'
        if topology_path.is_file() and data_path.is_file():
            topo=json.loads(topology_path.read_text(encoding='utf-8-sig'));domain=json.loads(data_path.read_text(encoding='utf-8-sig'))
            transfer_sheet=wb.create_sheet('Recovered floor Fz')
            try:
                from components.gravity.load_path_formulas import recovered_vertical_transfers,vertical_joint_balance
                elevations=[domain['base_z_m']]+[d['master_xyz'][2] for d in domain['diaphragms']]
                transfers=recovered_vertical_transfers(payload,elevations)
                transfer_sheet.append(list(transfers[0]) if transfers else ['No floor interfaces'])
                for row in transfers:transfer_sheet.append(list(row.values()))
                (out/'Gravity_Recovered_Floor_Fz.json').write_text(json.dumps(transfers,indent=2),encoding='utf-8')
                from components.model.assembly import apply_gravity_profile
                cfg=json.loads((model_dir/'OpenSees_Complete_Model_Config_V118.json').read_text(encoding='utf-8-sig'))
                meta=json.loads((model_dir/'OpenSees_Source_Model_Metadata_V118.json').read_text(encoding='utf-8-sig'))
                apply_gravity_profile(domain,cfg,payload['gravity_profile'],meta.get('pattern_types',{}))
                applied={}
                for pattern in domain['gravity'].values():
                    for tag,vector in pattern.items():applied[tag]=applied.get(tag,0.)+vector[2]
                if abs(-sum(applied.values())-report['applied_vertical_load_kN'])>0.01:
                    raise ValueError('Selected source ledger does not match solved applied gravity')
                joint_rows=vertical_joint_balance(payload,applied)
                joint_sheet=wb.create_sheet('Joint vertical balance')
                joint_sheet.append(list(joint_rows[0]))
                for row in joint_rows:joint_sheet.append(list(row.values()))
                (out/'Gravity_Joint_Vertical_Balance.json').write_text(json.dumps(joint_rows,indent=2),encoding='utf-8')
                # Use the same fully factored source ledger and native
                # solved element vectors; the legacy Fz sheet is unchanged.
                from components.gravity.load_path_formulas import recovered_interface_resultants
                full={}
                for pattern in domain['gravity'].values():
                    for raw,vec in pattern.items():
                        n=int(raw)
                        if len(vec)!=6:
                            raise ValueError('Expected six applied nodal components')
                        full[n]=[a+float(b) for a,b in zip(full.get(n,[0.]*6),vec)]
                mapping=[dict(tag=i,nodes=e['nodes'],category=e['category'],object=e['object'])
                         for i,e in enumerate(domain['frames']+domain['shells'],100001)]
                # Do not combine an old result with a regenerated source
                # ledger or element-label crosswalk, even if Fz totals agree.
                from components.inputs.project_output_layout import sha256_file
                expected_hashes=payload.get('model_input_sha256') or {}
                for path in (data_path,model_dir/'OpenSees_Complete_Model_Config_V118.json',
                             model_dir/'OpenSees_Source_Model_Metadata_V118.json'):
                    if expected_hashes.get(path.name)!=sha256_file(path):
                        raise ValueError('Six-DOF interface source identity missing or changed: '+path.name)
                cut_report=recovered_interface_resultants(payload,elevations,full,
                                                         source_elements=mapping)
                cut_report['source_result_sha256']=sha256_file(out/'Gravity_Result_V110.json')
                from components.inputs.output_contract import atomic_json
                atomic_json(out/'Gravity_Recovered_Interface_Resultants.json',cut_report)
                cut=wb.create_sheet('Six DOF interface resultants')
                order=cut_report['component_order']
                cut.append(['Elevation m','Crossing elements','Off-interface elements','Basis']+
                           [f'{kind} {c}' for kind in ('Cut','Below load','Above load','Below reaction',
                               'Above reaction','Lower residual','Upper residual') for c in order])
                for row in cut_report['interfaces']:
                    cut.append([row['elevation_m'],row['crossing_elements'],row['off_interface_elements'],
                                row['basis']]+[v for key in ('cut_resultant','applied_at_or_below',
                                'applied_above','reactions_at_or_below','reactions_above',
                                'lower_free_body_residual','upper_free_body_residual') for v in row[key]])
                parts=wb.create_sheet('Interface source objects')
                parts.append(['Elevation m','Category','ETABS object','Crossing elements']+order)
                for row in cut_report['source_object_contributions']:
                    parts.append([row['elevation_m'],row['category'],row['source_object'],
                                  row['crossing_elements'],*row['resultant']])
                cut.freeze_panes='E2';parts.freeze_panes='E2'
            except (ValueError,OSError,KeyError) as exc:
                transfer_sheet.append(['NOT_RECORDED',str(exc)])
            names={str(n['opensees_node_tag']):n['etabs_point_name'] for n in topo['node_map']}
            for r in reactions:
                tag=str(r['node_tag']);coord=domain['nodes'].get(tag,[])
                objects=sorted({str(e['object']) for e in domain['frames']+domain['shells'] if int(tag) in e['nodes']})
                provenance.append([int(tag),names.get(tag,''),'ETABS source node' if tag in names else 'Generated conforming mesh node',*coord,', '.join(objects)])
        provenance.append(['Note','Node and element tags use separate namespaces. A repeated number does not identify the same object.'])
        el = wb.create_sheet("Element Connectivity"); el.append(["OpenSees element", "Connected node tags"])
        for e in edges: el.append([e["tag"], ", ".join(map(str, e["nodes"]))])
        ef = wb.create_sheet("Element Local End Forces")
        ef.append(["OpenSees element", "N_i (kN)", "Vy_i (kN)", "Vz_i (kN)", "T_i (kN·m)", "My_i (kN·m)", "Mz_i (kN·m)", "N_j (kN)", "Vy_j (kN)", "Vz_j (kN)", "T_j (kN·m)", "My_j (kN·m)", "Mz_j (kN·m)"])
        for q in local_forces: ef.append([q[k] for k in ("tag", "N_i_kN", "Vy_i_kN", "Vz_i_kN", "T_i_kNm", "My_i_kNm", "Mz_i_kNm", "N_j_kN", "Vy_j_kN", "Vz_j_kN", "T_j_kNm", "My_j_kNm", "Mz_j_kNm")])
        for sheet in wb.worksheets:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            for cell in sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="1E3A5F"); cell.alignment = Alignment(wrap_text=True)
            for col in sheet.columns:
                letter = col[0].column_letter
                maxlen = max((len(str(c.value)) if c.value is not None else 0 for c in col), default=10)
                sheet.column_dimensions[letter].width = min(max(maxlen + 2, 14), 70)
        from OpenSees_Load_Path_V141 import add_formula_audit
        add_formula_audit(wb,Path(payload['model_script']).parent)
        wb.save(xlsx)
        return [out / "Gravity_Run_V110.log", out / "Gravity_Result_V110.json", xlsx] + figure_paths


def launch(parent=None):
    """Open the gravity analysis window.

    Args: parent is an optional Tk parent. With parent=None the window owns its
    own Tk root and this call runs its main loop until the window closes.

    Returns: the GravityAnalysisGUI instance.

    References:
        [REF docs/source/components/gravity/gui_and_reports.py.md]
    """
    gui = GravityAnalysisGUI(parent)
    if parent is None: gui.win.mainloop()
    return gui


if __name__ == "__main__": launch()

