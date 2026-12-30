"""Show thesis analysis runs inside the original Studio desktop applications.

[REF docs/source/components/ui/opensees_studio_native.py.md]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys

from components.inputs.export_mirror import require_unlinked_export_path
from components.nbc105.linear_combination_schedule import FOUNDATION_STATES
from components.nonlinear_time_history import core_wall_history, coupled_wall_history
from components.nonlinear_time_history.taylor_uls_pilot import FIVE_SECOND_METRICS, FIVE_SECOND_STATE, PILOT_STATE
from components.shared.file_hashing import sha256_file
from components.ui.nbc105_reference import desktop_references
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_direct_history import (
    DIRECT_HISTORY, DIRECT_HISTORY_LABEL, DIRECT_HISTORY_STATE, case_fingerprints,
)
from components.ui.opensees_studio_exchange import exchange_revisions, publish_revision
from components.ui.opensees_studio_inputs import (
    LINEAR_COMBINATIONS_ACTION, LINEAR_COMBINATIONS_LABEL, SLAB_TRANSFER_ACTION, SLAB_TRANSFER_LABEL,
    linked_gui_pairs, linked_linear_combinations,
)
from components.ui.opensees_studio_pilot import PILOT_ACTION, PILOT_LABEL
from components.ui import etabs_grid_display
from components.ui import opensees_studio_outrigger as outrigger
from components.ui import opensees_studio_wall_sets as wall_sets_ui
from components.ui import opensees_studio_run_all as run_all_ui
from components.ui import opensees_studio_sequence as sequence_ui
from components.ui import studio_device_workflow as devices_ui
from components.ui import opensees_studio_nbc_coverage as nbc_coverage_ui
from components.ui.opensees_studio_runs import (
    LIVE_COLUMNS, MODEL_CHECK_PREVIEWS, PILOT_MODAL_STATE, RESULT_STAGES, STAGES,
    matching_saved_runs, native_run_artifacts, read_live_nltha_progress, read_result_preview,
)
from components.ui.studio_workflow import CONTINUE_ACTION, CONTINUE_LABEL
from components.inputs.output_layout import canonical_stage_folder


_STAGE_LABELS = {canonical_stage_folder(stage): name for stage, name in RESULT_STAGES.items()}
_STUDIO_NAMES = {"openseespy": "OpenSeesPy Studio", "tcl": "Tcl-capable Studio"}
_NBC_COMBINATIONS = LINEAR_COMBINATIONS_ACTION
_LIVE_NLTHA = "LIVE_NLTHA_PROGRESS"
_NBC_REFERENCE_MODULES = {module.ACTION: module for _, module in desktop_references()}
_REFERENCE_ACTIONS = {action: module.TITLE for action, module in _NBC_REFERENCE_MODULES.items()}
_ANALYSIS_ACTIONS = {**STAGES, _LIVE_NLTHA: "Live nonlinear progress", _NBC_COMBINATIONS: LINEAR_COMBINATIONS_LABEL,
                     DIRECT_HISTORY: DIRECT_HISTORY_LABEL, PILOT_ACTION: PILOT_LABEL,
                     SLAB_TRANSFER_ACTION: SLAB_TRANSFER_LABEL, coupled_wall_history.ACTION: coupled_wall_history.LABEL,
                     core_wall_history.ACTION: core_wall_history.LABEL,
                     outrigger.ACTION: outrigger.LABEL, wall_sets_ui.ACTION: wall_sets_ui.LABEL,
                     sequence_ui.ACTION: sequence_ui.LABEL, run_all_ui.ACTION: run_all_ui.LABEL,
                     devices_ui.ACTION: devices_ui.LABEL, devices_ui.RUN_ACTION: devices_ui.RUN_LABEL,
                     devices_ui.STUDY_ACTION: devices_ui.STUDY_LABEL, devices_ui.OWN_ACTION: devices_ui.OWN_LABEL,
                     devices_ui.RESULTS_ACTION: devices_ui.RESULTS_LABEL,
                     nbc_coverage_ui.ACTION: nbc_coverage_ui.LABEL, **_REFERENCE_ACTIONS,
                     CONTINUE_ACTION: CONTINUE_LABEL}
_HISTORY_STAGES = ("LTHA", "NLTHA")
_HISTORY_FOLDERS = frozenset(canonical_stage_folder(stage) for stage in _HISTORY_STAGES)
_MRSM_FOLDERS = frozenset([canonical_stage_folder("MRSM")])


def _linked_run_picker(window):
    from PySide6.QtWidgets import QInputDialog

    stages = (*STAGES, _NBC_COMBINATIONS, sequence_ui.ACTION, run_all_ui.ACTION, *devices_ui.ACTIONS)
    choices = {_ANALYSIS_ACTIONS[stage]: stage for stage in stages}
    picked, accepted = QInputDialog.getItem(
        window, "Run linked thesis analysis",
        "Select an analysis for the saved OpenSees assembly.", list(choices), 0, False)
    if accepted:
        window._open_gui_stage(choices[picked])


def _beam_runner(window, case):
    from PySide6.QtWidgets import QMessageBox
    try:
        if _net_review(window._beam_review, case):
            from components.ui.p28_panel import open_panel
            return open_panel(case)
        from components.ui.studio_line_beams import beam_project
        if not window._gui_runs.current() or beam_project(case, window._thesis_edition) != window._beam_review:
            raise ValueError("Reopen the current beam export to run the matching scripts.")
        subprocess.Popen([sys.executable, "-m", "components.ui.opensees_studio_run_all", str(case.root),
                          "--beam-runner", window._thesis_edition], cwd=Path(__file__).resolve().parents[2],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (ValueError, OSError, RuntimeError) as exc:
        QMessageBox.warning(window, "Beam analysis", str(exc))


def _route_bound_run(window, stage=None):
    runs = getattr(window, "_gui_runs", None)
    if runs is None:
        return False
    if not runs.current():
        if not window._is_thesis_review():
            return False
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(window, "Reopen linked thesis analysis",
                                "Open this review with its matching launcher or Module 37 to use the saved assembly.")
        return True
    if isinstance(getattr(window, "_beam_review", None), Path):
        window._open_gui_stage(stage)
        return True
    if sequence_ui.ACTION not in window._gui_stages:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(window, "Linked thesis analysis",
                                "This export is view only. Open a complete export in Module 37.")
    elif stage is None:
        _linked_run_picker(window)
    else:
        window._open_gui_stage(stage)
    return True


def _verified_masters(project, case):
    """Return the full set of element-free nodes only for intact retained floors."""
    from components.ui.opensees_studio_view import _MASTER_RESTRAINTS

    used = {n for e in project.elements.values() for n in e.nodes}
    attached = used.union(s.node for s in project.springs.values())
    free = [tag for tag in project.nodes if tag not in attached]
    floors = case.payload.get("diaphragms", ())
    if not free or len(free) != len(floors) or len(floors) != len(project.constraints):
        return []
    expected = {int(f["master_tag"]): f for f in floors}
    if set(free) != set(expected):
        return []
    seen = set()
    for group in project.constraints.values():
        floor = expected.pop(group.master, None)
        if not floor or group.kind != "rigid_diaphragm" or group.perp != 3:
            return []
        node = project.nodes[group.master]
        slaves = set(group.slaves)
        if (list(node.support) != _MASTER_RESTRAINTS or not slaves or not slaves <= used
                or len(slaves) != len(group.slaves) or seen.intersection(slaves)
                or slaves != set(map(int, floor["slave_node_tags"]))
                or [node.x, node.y, node.z] != [v * 1000 for v in floor["master_xyz"]]):
            return []
        seen.update(slaves)
    return free


def _tcl_check(project, case):
    from app import opsgen

    errors, warnings = opsgen.check_model(project)
    masters = _verified_masters(project, case)
    # Studio 1.0.34 counts elements and springs only in this specific check.
    orphan = (f"{len(masters)} node(s) are not connected to any element "
              f"(e.g. {masters[:6]}). Delete them or connect them.")
    if masters and orphan in errors:
        errors.remove(orphan)
    return errors, warnings, masters


def _analysis_dock(window, case):
    from PySide6.QtWidgets import QDockWidget, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget
    from components.inputs.project_workbooks import source_limit_state

    if not case.can_launch_analyses:
        return
    dock = QDockWidget("Direct OpenSeesPy", window)
    dock.setObjectName("ThesisAnalysis")
    scroll = QScrollArea(dock)
    scroll.setWidgetResizable(True)
    body = QWidget()
    layout = QVBoxLayout(body)
    state = source_limit_state(case.root)[0] or "ULS + SLS"
    if json.loads(case.config_path.read_bytes()).get("core_trial"):
        state = f"{case.root.name} · linear section trial"
    policy = case.payload.get("etabs_beam_weight_policy", "Unknown beam weight basis")
    heading = QLabel(f"{state} · {case.model_sha256[:12]}\n{policy.replace('_', ' ').title()}\n"
                     "Run the saved assembly here. The model tree shows the review copy.")
    heading.setWordWrap(True)
    heading.setToolTip(str(case.root))
    layout.addWidget(heading)
    from components.ui import element_sizes, progress_board
    if case.root.name in progress_board.LAYOUTS:
        def open_progress(*_):
            from PySide6.QtWidgets import QMessageBox
            try:
                progress_board.start(case.root.parent)
            except OSError as error:
                QMessageBox.warning(window, progress_board.TITLE, str(error))
        progress = QPushButton(progress_board.TITLE)
        progress.setObjectName("Thesis_progress_3d")
        progress.clicked.connect(open_progress)
        layout.addWidget(progress)
        from components.nbc105 import slab550_setup as qa
        if case.root.parent.name == qa.STUDY:
            def review_trials(*_):
                from PySide6.QtWidgets import QMessageBox
                try:
                    qa.show_trial(case.root.parent, case.root.name, case.model_sha256)
                except (KeyError, OSError, ValueError, TypeError) as error:
                    QMessageBox.warning(window, qa.REVIEW_TITLE, str(error))
            joint_review = QPushButton(qa.REVIEW_TITLE)
            joint_review.setObjectName("Thesis_joint_review")
            joint_review.clicked.connect(review_trials)
            layout.addWidget(joint_review)
    plate_mm = element_sizes.embedded_plate(case)
    if plate_mm:
        from components.ui.p28_panel import open_panel, _net_study       # every plate needs it, not only 28 mm
        def open_plated_ifc(*_):
            from PySide6.QtWidgets import QMessageBox
            try:
                element_sizes.open_plated_ifc(case)
            except (KeyError, OSError, ValueError, RuntimeError) as error:
                QMessageBox.warning(window, "Wall plate IFC", str(error))
        plated_ifc = QPushButton(f"Plate {plate_mm} mm · Revit")
        plated_ifc.clicked.connect(open_plated_ifc)
        layout.addWidget(plated_ifc)
        if str(plate_mm) == "28":
            title = "Net M45 · 3D and results" if _net_study(case) else "P28 · Whole building"
            if case.root.parent.name == "CHS457":
                title = "CHS 457 · M45 / M60 and Revit"
            system = QPushButton(title)
            system.clicked.connect(lambda *_: open_panel(case))
            layout.addWidget(system)
    if isinstance(getattr(window, "_beam_review", None), Path):
        from components.ui.studio_member_groups import controls
        heading.setText(f"{state} · TBI beam geometry · 600 × 1500 mm\n"
                        "Use the linked scripts for shear, joints and pier transfers. Studio edits are view only.")
        controls(window, layout)
        if plate_mm:
            heading.setText(f"{state} · {plate_mm} mm centred plate already included · P25 comparisons excluded")
            if _net_study(case):
                from components.nbc105.chs406 import SOURCE20
                gauge = "20" if case.root.parent.name == SOURCE20 else "19.05"
                heading.setText(f"{case.root.name} · M45 · CHS 406.4 × {gauge} · 28 mm plate\nAssignment view only. Open Net M45 for verified runs.")
            return _attach_dock(window, body, layout, dock, scroll)
        run = QPushButton("Run beam model…")
        run.setObjectName("ThesisBeamRun")
        run.clicked.connect(lambda: _beam_runner(window, case))
        layout.addWidget(run)

        def beam_results():
            import webbrowser
            from PySide6.QtWidgets import QMessageBox
            from components.nbc105.r90_fixed_detail import snapshot

            detail = snapshot(case, beam=True)
            if detail is None:
                QMessageBox.information(window, "Explicit beams", "Use Run beam model → Run all + member checks for a matching report.")
                return
            webbrowser.open(Path(detail["page"]).as_uri())

        report = QPushButton("Beam results and reinforcement")
        report.setObjectName("ThesisBeamResults")
        report.clicked.connect(beam_results)
        layout.addWidget(report)
        from components.nbc105.r90_plate_static import plate_page
        if plate_page(case):
            def open_plate():
                import webbrowser
                from PySide6.QtWidgets import QMessageBox
                page = plate_page(case)
                if page:
                    webbrowser.open(page.as_uri())
                else:
                    QMessageBox.warning(window, "Wall plate", "Regenerate the matching wall plate comparison.")
            plate = QPushButton("Wall plate · fixed forces")
            plate.clicked.connect(open_plate)
            layout.addWidget(plate)

        def open_p25(_checked=False, *, details=False):
            import webbrowser
            from PySide6.QtWidgets import QMessageBox
            from components.nbc105.p25_review import page
            report = page(case)
            if details and report:
                from components.nbc105.p25_detail_report import current
                report = current(report.parent)
            if report:
                webbrowser.open(report.as_uri())
            else:
                QMessageBox.information(window, "Updated mass", "Use Run beam model → 25 mm embedded plate.")
        study = QPushButton("P25 results · Python / Tcl · IFC")
        study.clicked.connect(open_p25)
        layout.addWidget(study)
        details_button = QPushButton("Plate sensitivity · H6 · details")
        details_button.clicked.connect(lambda *_: open_p25(details=True))
        layout.addWidget(details_button)
        def open_boundary(*_):
            import webbrowser
            from PySide6.QtWidgets import QMessageBox
            from components.nbc105.p25_boundary_review import page
            report = page(case)
            if report:
                webbrowser.open(report.as_uri())
            else:
                QMessageBox.information(window, "R90 / P25", "No matching Boundary25 review. See docs/validation/P25_BOUNDARY.md.")
        boundary_button = QPushButton("Plate & ribs · C-H6.2 · Revit")
        boundary_button.clicked.connect(open_boundary)
        layout.addWidget(boundary_button)
        return _attach_dock(window, body, layout, dock, scroll)
    from components.model.outrigger_layout import PRESETS
    if case.root.name in PRESETS and hasattr(window, "_thesis_edition"):
        from PySide6.QtWidgets import QComboBox, QMessageBox
        if json.loads(case.config_path.read_bytes()).get("core_trial"):
            try:
                inventory = element_sizes.inventory(case)
                sizes = QLabel("\n".join(element_sizes.lines(inventory)))
                sizes.setObjectName("Thesis_size_summary")
                sizes.setWordWrap(True)
                layout.addWidget(sizes)
                from components.ui.studio_member_groups import controls
                controls(window, layout)
                view = QPushButton("All element sizes")
                view.setObjectName("Thesis_element_sizes")
                def show_sizes():
                    try:
                        element_sizes.show(case, inventory)
                    except (OSError, ValueError) as error:
                        QMessageBox.warning(window, "Element sizes", str(error))
                view.clicked.connect(show_sizes)
                layout.addWidget(view)
                from components.sections import retained_fvd
                row = retained_fvd.selection(case)
                if row:
                    from components.model import r90_wall_mesh
                    mesh = QPushButton("Wall and coupling mesh")
                    mesh.setObjectName("Thesis_WallMesh")

                    def show_mesh():
                        try:
                            from components.ui.opensees_studio_module import _same_case
                            r90_wall_mesh.show(_same_case(case))
                        except (KeyError, OSError, ValueError, RuntimeError) as error:
                            QMessageBox.warning(window, "Wall mesh", str(error))

                    mesh.clicked.connect(show_mesh)
                    layout.addWidget(mesh)
                    sizing = QPushButton("R90 · M5 columns 90 / 110" if row["layout"] == "M5"
                                         else "R90 · ESM, MRSM and Cd 5200")
                    sizing.setObjectName("Thesis_R90")
                    sizing.setToolTip(retained_fvd.label(row))
                    def show_retained(_clicked=False, *, checks=False):
                        try:
                            retained_fvd.open_report(load_case(case.root), checks=checks)
                        except (OSError, ValueError, KeyError) as error:
                            QMessageBox.warning(window, "R90 sizing", str(error))
                    sizing.clicked.connect(show_retained)
                    layout.addWidget(sizing)
                    detail = QPushButton("Diagonals · Annex B · IS shear")
                    detail.setObjectName("Thesis_R90_Checks")
                    detail.setToolTip(retained_fvd.check_label(row))
                    detail.clicked.connect(lambda *_: show_retained(checks=True))
                    layout.addWidget(detail)
                    history = QPushButton("R90 · LTHA / NLTHA controls")
                    history.setObjectName("Thesis_R90_History")
                    history.setToolTip("Check ESM and MRSM references before starting any selected history.")
                    history.clicked.connect(lambda *_: _start_stage_window(case, run_all_ui.ACTION))
                    layout.addWidget(history)
            except (ValueError, KeyError, TypeError, OSError) as error:
                layout.addWidget(QLabel(f"Element sizes unavailable · {error}"))
        layouts = QComboBox()
        layouts.setObjectName("Thesis_layout")
        layouts.addItems(list(PRESETS))
        layouts.setCurrentText(case.root.name)
        layouts.setToolTip(str(case.root.parent))
        layout.addWidget(QLabel(f"Layout study · {case.root.parent.name}"))
        layout.addWidget(layouts)
        switch = QPushButton("Open selected layout")
        switch.setObjectName("Thesis_open_layout")

        def open_sibling():
            try:
                if not window._gui_runs.current():
                    raise ValueError("Reopen the linked project before switching layouts.")
                root = case.root.parent
                source = run_all_ui.study_source(root)
                if source["template"] != json.loads(case.config_path.read_bytes())["outrigger_layout"]["source_sha256"]:
                    raise ValueError("The source changed. Reopen this study.")
                other = run_all_ui.saved_layout(root, layouts.currentText(), source)
                run_all_ui.open_layout_project(other, window._thesis_edition)
            except Exception as exc:
                QMessageBox.warning(window, "Open saved layout", str(exc))

        switch.clicked.connect(open_sibling)
        layout.addWidget(switch)
        linear_button = QPushButton("M0–M6 ESM / MRSM")
        linear_button.setObjectName("Thesis_linear_layouts")

        def run_linear():
            try:
                if not window._gui_runs.current():
                    raise ValueError("Reopen the linked model before running analyses.")
                run_all_ui.study_source(case.root.parent)
                _start_stage_window(case, run_all_ui.ACTION, linear=True)
            except Exception as exc:
                QMessageBox.warning(window, "Linear checks", str(exc))

        linear_button.clicked.connect(run_linear)
        layout.addWidget(linear_button)
        quarter = QPushButton("25% independent frame")
        quarter.setObjectName("Thesis_frame_quarter")
        quarter.setToolTip("Check the seven saved ULS frame designs separately from Annex B.")

        def run_frame_report(button, make):
            title = button.text()
            from tempfile import mkdtemp
            from PySide6.QtCore import QTimer
            from components.nonlinear_time_history.batch_execution import _native_worker_environment

            try:
                if not window._gui_runs.current():
                    raise ValueError("Reopen the linked model before running analyses.")
                log = Path(mkdtemp(prefix="frame25-")) / "check.log"
                with log.open("xb") as stream:
                    worker = subprocess.Popen(
                        make(case.root.parent),
                        cwd=Path(__file__).resolve().parents[2], env=_native_worker_environment(),
                        stdout=stream, stderr=subprocess.STDOUT,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except (OSError, RuntimeError, ValueError) as error:
                QMessageBox.warning(window, title, str(error))
                return
            button.setEnabled(False)
            button.setText("Checking M0–M6…")
            timer = QTimer(button)

            def poll():
                if worker.poll() is None:
                    return
                timer.stop()
                timer.deleteLater()
                button.setEnabled(True)
                button.setText(title)
                output = log.read_text(encoding="utf-8", errors="replace")
                if worker.returncode:
                    QMessageBox.warning(window, title, output[-500:] + f"\n{log}")
                else:
                    button.setToolTip(output.strip().splitlines()[-1] if output.strip() else "See REPORTS")

            timer.timeout.connect(poll)
            timer.start(750)

        quarter.clicked.connect(lambda: run_frame_report(quarter, run_all_ui.frame_quarter_command))
        layout.addWidget(quarter)
        proposal = QPushButton("Size480 beam redesign")
        proposal.setObjectName("Thesis_size480_beams")
        proposal.setToolTip("Proposed reinforcement for ESM, MRSM and 25% frames. Leaves original cages unchanged.")
        proposal.clicked.connect(lambda: run_frame_report(proposal, run_all_ui.beam480_command))
        layout.addWidget(proposal)
        detail = QPushButton("Size480 detail & stability")
        detail.setObjectName("Thesis_size480_detail")
        detail.setToolTip("Review wall cages, anchorage, M2 column 985 and independent frame P-Delta.")
        detail.clicked.connect(lambda: run_frame_report(detail, run_all_ui.detail480_command))
        layout.addWidget(detail)
        cages_button = QPushButton("Size480 bars & anchorage")
        cages_button.setObjectName("Thesis_size480_cages")
        cages_button.setToolTip("Check joint paths, splices, foundation starters and separate IS shear demands.")
        cages_button.clicked.connect(lambda: run_frame_report(cages_button, run_all_ui.cages480_command))
        layout.addWidget(cages_button)
        if case.config_path and "anchored480" in json.loads(case.config_path.read_bytes()):
            replay = QPushButton("Recheck bars and ties")
            replay.setObjectName("Thesis_anchored480")
            replay.setToolTip("Compare original and revised bars, anchorage and confinement for M0–M6. Separate Annex B and IS shear tables.")
            replay.clicked.connect(lambda: run_frame_report(replay, run_all_ui.anchored480_command))
            layout.addWidget(replay)
    for key, label in ((run_all_ui.ACTION, "Run all checks"), (sequence_ui.ACTION, "Model & readiness"),
                        (_NBC_COMBINATIONS, "Cases & combinations"),
                       (devices_ui.ACTION, "FVD sizing & motions"),
                       (devices_ui.RUN_ACTION, "Run damped NLTHA"), (devices_ui.OWN_ACTION, "My own checks"),
                       (devices_ui.RESULTS_ACTION, "Reports & sources"),
                       *STAGES.items(), (wall_sets_ui.ACTION, "Wall assignments"),
                       (outrigger.ACTION, "Outrigger layouts"), (_LIVE_NLTHA, "Live NLTHA"),
                       (CONTINUE_ACTION, "Module 37 · all tools")):
        button = QPushButton(label.replace("&", "&&"))
        button.setObjectName(f"Thesis_{key}")
        button.clicked.connect(lambda checked=False, stage=key: _route_bound_run(window, stage))
        layout.addWidget(button)
    _attach_dock(window, body, layout, dock, scroll)


def _attach_dock(window, body, layout, dock, scroll):
    from PySide6.QtCore import Qt
    layout.addStretch()
    scroll.setWidget(body)
    scroll.setMinimumWidth(body.sizeHint().width() + 24)
    dock.setWidget(scroll)
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
    window._gui_runs.changed.connect(lambda: dock.setVisible(window._gui_runs.current()))
    window._thesis_dock = dock


def _install_ogunc_run_routes(controller):
    def bind(original, stage):
        def run(instance):
            if not _route_bound_run(instance._window, stage):
                return original(instance)
        return run

    controller.run = bind(controller.run, None)
    controller.run_selected = bind(controller.run_selected, None)
    controller.run_all = bind(controller.run_all, run_all_ui.ACTION)


def _start_stage_window(case, stage, *, linear=False):
    subprocess.Popen(
        [sys.executable, "-m", "components.ui.opensees_studio_module",
         "--export", str(case.root), "--config-sha256", case.config_sha256,
         "--source-edb-sha256", case.source_edb_sha256 or "",
         "--model-sha256", case.model_sha256, *(["--linear-layouts"] if linear else []), "--stage", stage],
        cwd=Path(__file__).resolve().parents[2],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _open_gui_stage(window, case, runs, stage, *, edition=None):
    from PySide6.QtWidgets import QMessageBox

    if isinstance(getattr(window, "_beam_review", None), Path):
        return _beam_runner(window, case)
    if stage in _NBC_REFERENCE_MODULES:
        return _open_nbc_reference(window, _NBC_REFERENCE_MODULES[stage])
    if stage == DIRECT_HISTORY and edition:
        return _open_direct_history(window, case, runs, edition)
    if stage == _NBC_COMBINATIONS and runs.current():
        return _show_linear_combinations(window, case)
    if stage == _LIVE_NLTHA and runs.current():
        return _show_live_nltha(window, case, runs)
    if not runs.current() or not (case.can_launch_analyses or stage == nbc_coverage_ui.ACTION) or stage not in (
            *STAGES, PILOT_ACTION, SLAB_TRANSFER_ACTION, coupled_wall_history.ACTION,
            core_wall_history.ACTION, outrigger.ACTION, wall_sets_ui.ACTION, sequence_ui.ACTION, run_all_ui.ACTION, *devices_ui.ACTIONS,
            nbc_coverage_ui.ACTION, CONTINUE_ACTION):
        return
    try:
        current = load_case(case.root)
        if (current.model_sha256, current.config_sha256, current.source_edb_sha256) != (
                case.model_sha256, case.config_sha256, case.source_edb_sha256):
            raise ValueError("The export changed. Reopen the linked project from Module 37.")
        _start_stage_window(case, stage)
    except (OSError, ValueError) as error:
        QMessageBox.warning(window, "Linked GUI analysis", str(error))


def _open_nbc_reference(window, reference):
    from PySide6.QtWidgets import QMessageBox

    try:
        subprocess.Popen([sys.executable, "-m", reference.__name__],
                         cwd=Path(__file__).resolve().parents[2],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as error:
        QMessageBox.warning(window, reference.TITLE, str(error))


def _stage_title(stage, label):
    return f"{label} (GUI controls)" if stage in STAGES else label


def _stage_action(key):
    if key == f"stage:{_LIVE_NLTHA}":
        return "View progress"
    if key == f"stage:{_NBC_COMBINATIONS}":
        return "View combinations"
    if key == f"stage:{DIRECT_HISTORY}":
        return "Run trial"
    if key == f"stage:{PILOT_ACTION}":
        return "Pilot controls"
    if key == f"stage:{outrigger.ACTION}":
        return "Configure layout"
    if key == f"stage:{wall_sets_ui.ACTION}":
        return "Choose wall set modes"
    if key == f"stage:{sequence_ui.ACTION}":
        return "Open sequence"
    if key == f"stage:{run_all_ui.ACTION}":
        return "Run all checks"
    if key == f"stage:{devices_ui.ACTION}":
        return "FVD sizing & motions"
    if key == f"stage:{devices_ui.RUN_ACTION}":
        return "Run damped NLTHA"
    if key == f"stage:{nbc_coverage_ui.ACTION}":
        return "Open register"
    if key in (f"stage:{coupled_wall_history.ACTION}", f"stage:{core_wall_history.ACTION}"):
        return "Wall diagnostic controls"
    if key == f"stage:{SLAB_TRANSFER_ACTION}":
        return "Inspect load transfer"
    if key and key.startswith("stage:") and key.removeprefix("stage:") in _REFERENCE_ACTIONS:
        return "Open NBC reference"
    return "Open GUI controls" if key and key.startswith("stage:") else "View results"


def _show_live_nltha(window, case, runs):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QDialog, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout

    dialog = QDialog(window)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.setWindowTitle("Live nonlinear progress")
    dialog.resize(800, 330)
    layout = QVBoxLayout(dialog)
    title = QLabel(dialog)
    title.setTextFormat(Qt.TextFormat.PlainText)
    layout.addWidget(title)
    table = QTableWidget(0, len(LIVE_COLUMNS), dialog)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setHorizontalHeaderLabels(("Case", "Status", "Accepted (s)", "Target (s)", "Est. finish", "Time left"))
    table.verticalHeader().hide()
    layout.addWidget(table)
    observed = QLabel(dialog)
    observed.setTextFormat(Qt.TextFormat.PlainText)
    layout.addWidget(observed)
    latest = None

    def refresh():
        nonlocal latest
        data = read_live_nltha_progress(case) if runs.current() else None
        if data == latest and title.text():
            return
        latest = data
        title.setText(data["title"] if data else "Awaiting progress for this assembly")
        observed.setText(f"As of {data['observed_local']}" if data else "")
        table.setRowCount(len(data["rows"]) if data else 0)
        for index, row in enumerate(data["rows"] if data else ()):
            for column, key in enumerate(LIVE_COLUMNS):
                table.setItem(index, column, QTableWidgetItem(row[key]))
        table.resizeColumnsToContents()

    timer = QTimer(dialog)
    timer.timeout.connect(refresh)
    timer.start(3000)
    refresh()
    dialog.show()
    return dialog


def _show_linear_combinations(window, case):
    from tempfile import mkdtemp
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import (
        QDialog, QDialogButtonBox, QLabel, QMessageBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
    )
    from components.inputs.project_workbooks import source_limit_state

    title = _ANALYSIS_ACTIONS[_NBC_COMBINATIONS]
    try:
        current = load_case(case.root)
        if case_fingerprints(current) != case_fingerprints(case):
            raise ValueError("The converted model changed. Reopen the linked export.")
        rows = linked_linear_combinations(current)
    except (OSError, ValueError) as error:
        QMessageBox.warning(window, title, str(error))
        return
    if not rows:
        QMessageBox.information(window, title, "This export has no unfactored load patterns.")
        return
    dialog = QDialog(window)
    dialog.setWindowTitle(title)
    dialog.resize(1100, 590)
    layout = QVBoxLayout(dialog)
    note = QLabel("Linear ESM and MRSM · source load factors, earthquake cases and readiness")
    layout.addWidget(note)
    table = QTableWidget(len(rows), 7, dialog)
    table.setHorizontalHeaderLabels(
        ("Case", "State", "Clause", "Source pattern factors", "Earthquake", "Additional action", "Status"))
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    for i, row in enumerate(rows):
        terms = " + ".join(f"{factor:g} × {name}" for name, factor in row["load_pattern_factors"].items())
        earthquake = " ".join(
            f"{row[axis + '_factor']:+g} {axis} {ecc}".strip()
            for axis, ecc in (("Ex", row["X_eccentricity"]), ("Ey", row["Y_eccentricity"]),
                              ("E", "incl. vertical")) if row[axis + "_factor"])
        additional = (f"{row['additional_factor']:g} × {row['additional_action']}"
                      if row["additional_action"] else "")
        for j, value in enumerate((row["case"], row["state"], row["clause"], terms,
                                   earthquake, additional, row["status"].replace("_", " "))):
            item = QTableWidgetItem(value)
            item.setToolTip("\n".join(text for text in (row["system_basis"], row["note"]) if text))
            table.setItem(i, j, item)
    table.resizeColumnsToContents()
    table.setSortingEnabled(True)
    layout.addWidget(table)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=dialog)
    solve = buttons.addButton("Run first-order ESM and MRSM combinations",
                              QDialogButtonBox.ButtonRole.ActionRole)
    state, _ = source_limit_state(current.root)
    solve.setEnabled(current.can_launch_analyses and state in ("ULS", "SLS"))
    solve.setToolTip("Uses the matched NBC workbook. Use Run all checks to enter site values or run both limit states. "
                     "OpenSeesPy reactions and frame actions including the MRSM residual-mass check.")
    timer = QTimer(dialog)
    timer.setInterval(1500)

    def start():
        try:
            case_now = load_case(current.root)
            if case_fingerprints(case_now) != case_fingerprints(current):
                raise ValueError("The converted model changed. Reopen the linked export.")
            work = Path(mkdtemp(prefix="NBC105-linear-studio-"))
            log = work / "OpenSees.log"
            with log.open("xb") as stream:
                worker = subprocess.Popen(
                    [sys.executable, "-u", "-X", "utf8", "-m",
                     "components.nbc105.linear_foundation_combinations", str(current.root),
                     str(work / "Results"), "--publish", "--state", state, "--expected-source",
                     *(value or "" for value in case_fingerprints(current))],
                    cwd=Path(__file__).resolve().parents[2],
                    stdout=stream, stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except (OSError, ValueError) as error:
            QMessageBox.warning(dialog, title, str(error))
            return
        solve.setEnabled(False)
        note.setText(f"OpenSeesPy {state} combinations running. Log at {log}")

        def refresh():
            result = worker.poll()
            if result is None:
                return
            timer.stop()
            timer.timeout.disconnect(refresh)
            solve.setEnabled(True)
            note.setText(
                "Both sets of combinations are available in the linked Results viewer."
                if result == 0 else f"OpenSeesPy stopped with exit code {result}. Check {log}"
            )

        timer.timeout.connect(refresh)
        timer.start()

    solve.clicked.connect(start)
    everything = buttons.addButton("Run all checks…", QDialogButtonBox.ButtonRole.ActionRole)
    everything.setEnabled(current.can_launch_analyses)
    everything.clicked.connect(lambda: _start_stage_window(current, run_all_ui.ACTION))
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.exec()
    dialog.deleteLater()


def _open_direct_history(window, case, runs, edition):
    from PySide6.QtCore import QProcess, Qt
    from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox, QProgressDialog

    if not runs.current() or not case.can_launch_analyses:
        return
    title = DIRECT_HISTORY_LABEL
    try:
        pairs = linked_gui_pairs(case)
    except (OSError, ValueError) as error:
        QMessageBox.warning(window, title, str(error))
        return
    if not pairs:
        QMessageBox.information(window, title, "This export has no linked ground-motion pairs.")
        return
    events = [pair["pair_id"] for pair in pairs]
    from components.nbc105.slab550_setup import preferred_event
    primary = preferred_event(case.root.parent)
    event, ok = QInputDialog.getItem(window, title, "Registered A/B ground-motion pair",
                                     events, events.index(primary) if primary in events else 0, False)
    if not ok:
        return
    orientation, ok = QInputDialog.getItem(window, title, "Apply the two components in",
                                           ["XY", "YX"], 0, False)
    if not ok:
        return
    duration, ok = QInputDialog.getDouble(
        window, title, "Duration in seconds. Use a multiple of the record interval (maximum 1 s).",
        0.10, 0.001, 1.0, 3,
    )
    if not ok:
        return
    workbook, _ = QFileDialog.getOpenFileName(
        window, "Select the completed Taylor sizing workbook", str(case.root), "Excel workbooks (*.xlsx)")
    if not workbook:
        return

    progress = QProgressDialog("Starting OpenSeesPy…", "", 0, 0, window)
    progress.setWindowTitle(title)
    progress.setWindowModality(Qt.WindowModality.WindowModal)
    progress.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
    progress.setCancelButton(None)
    process = QProcess(progress)
    process.setWorkingDirectory(str(Path(__file__).resolve().parents[2]))
    process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
    recent = ""

    def read_output():
        nonlocal recent
        recent = (recent + bytes(process.readAllStandardOutput()).decode("utf-8", errors="replace"))[-4000:]
        line = recent.rstrip().splitlines()[-1:] or ["Starting OpenSeesPy…"]
        progress.setLabelText(line[0][:135])

    def completed(code, _exit_status):
        read_output()
        progress.close()
        progress.deleteLater()
        if code or _exit_status != QProcess.ExitStatus.NormalExit:
            QMessageBox.warning(window, title, recent.strip() or "OpenSeesPy stopped before publishing results.")
        else:
            QMessageBox.information(window, title,
                                    "Trial completed. The saved run is available in the linked Results viewer.")
        runs.refresh()

    def process_error(error):
        if error == QProcess.ProcessError.FailedToStart:
            progress.close()
            progress.deleteLater()
            QMessageBox.warning(window, title, process.errorString())

    process.readyReadStandardOutput.connect(read_output)
    process.finished.connect(completed)
    process.errorOccurred.connect(process_error)
    progress.show()
    process.start(sys.executable, [
        "-u", "-X", "utf8", "-m", "components.ui.opensees_studio_direct_history",
        str(case.root), workbook, event, orientation, str(duration), edition, *case_fingerprints(case),
    ])


def _open_tcl_gui_history(window, case, runs, *, allow_direct=False):
    if runs is None or not runs.current():
        return False

    from PySide6.QtWidgets import QInputDialog, QMessageBox

    if not case.can_launch_analyses:
        QMessageBox.information(window, "Time History",
                                "Open a complete converted export to configure a linked time-history analysis.")
        return True

    choices = {STAGES[stage]: stage for stage in _HISTORY_STAGES}
    if allow_direct:
        choices = {DIRECT_HISTORY_LABEL: DIRECT_HISTORY, PILOT_LABEL: PILOT_ACTION,
                   coupled_wall_history.LABEL: coupled_wall_history.ACTION,
                   core_wall_history.LABEL: core_wall_history.ACTION, **choices}
    selected, accepted = QInputDialog.getItem(
        window, "Time History", "Choose the analysis for this converted model.",
        list(choices), 0, False,
    )
    if accepted:
        stage = choices[selected]
        if stage == DIRECT_HISTORY:
            _open_gui_stage(window, case, runs, stage, edition="tcl")
        else:
            _open_gui_stage(window, case, runs, stage)
    return True


def _latest_stage_result_key(runs, folders):
    if runs is None or not runs.current():
        return None
    return next((key for key, row in runs.rows.items() if row["stage"] in folders), None)


def _tcl_history_result_key(runs):
    return _latest_stage_result_key(runs, _HISTORY_FOLDERS)


def _add_source_paths(source, edition):
    root = source / "src" if edition == "openseespy" else source
    extras = source / ".thesis-deps"
    paths = [str(root)]
    if extras.is_dir():
        paths.append(str(extras))
    sys.path[:0] = paths
    os.environ["PYTHONPATH"] = os.pathsep.join(paths)


def _net_review(project, case):
    from components.ui.p28_panel import _net_study
    return project.parent.name == "Views" and _net_study(case)


def _load_link(args):
    project_path = require_unlinked_export_path(args.project.expanduser().absolute())
    case = load_case(args.export)
    if project_path.parent.name == "Views" and project_path.parent.parent.name == "ALL_LAYOUTS":
        from components.ui.p28_panel import _net_study
        if _net_study(case):
            from components.nbc105.chs406_report import asset
            kind = {"openseespy": "osmodel", "tcl": "ospj"}[args.edition]
            if case.model_sha256 != args.model_sha256 or asset(case, kind) != project_path:
                raise ValueError("Reopen the matching CHS406 view.")
            return case, project_path
    trace = require_unlinked_export_path(project_path.with_suffix(".materials.json"))
    evidence = json.loads(trace.read_bytes())
    if (case.model_sha256 != args.model_sha256 or evidence.get("model_sha256") != case.model_sha256
            or ("linked_config_sha256" in evidence and evidence["linked_config_sha256"] != case.config_sha256)
            or ("linked_source_edb_sha256" in evidence and evidence["linked_source_edb_sha256"] != case.source_edb_sha256)
            or evidence.get("studio_project_sha256") != sha256_file(project_path)):
        raise ValueError("The Studio project and selected thesis assembly do not match. Open a fresh case review.")
    return case, project_path


def _run_snapshot(case):
    model = require_unlinked_export_path(case.model_path)
    config = require_unlinked_export_path(case.config_path)
    if sha256_file(model) != case.model_sha256 or sha256_file(config) != case.config_sha256:
        raise ValueError("The saved assembly changed. Open its current Studio review from Module 37.")
    return sorted(matching_saved_runs(case) + exchange_revisions(case),
                  key=lambda row: row["run_id"].replace("-", "").replace(":", ""), reverse=True)


def _linked_runs(window, case, current_model):
    from PySide6.QtCore import QObject, Signal, QTimer

    class LinkedRuns(QObject):
        changed = Signal()

        def __init__(self):
            super().__init__(window)
            self.rows = {}
            self.original_model = current_model()
            self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="thesis-studio-results")
            self.pending = self.pool.submit(_run_snapshot, case)
            self.ticks = 0
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.refresh)
            self.timer.start(1250)
            window.destroyed.connect(
                lambda *_: self.pool.shutdown(wait=False, cancel_futures=True))

        def current(self):
            return current_model() == self.original_model

        def get(self, key):
            return self.rows.get(key) if self.current() else None

        def update_rows(self, rows):
            updated = {f"gui:{row['run']}": row for row in rows}
            if updated != self.rows:
                self.rows = updated
                self.changed.emit()

        def refresh(self):
            self.ticks += 1
            if not self.current():
                self.update_rows([])
                return
            if self.pending is not None and self.pending.done():
                try:
                    self.update_rows(self.pending.result())
                except (OSError, ValueError):
                    self.update_rows([])
                self.pending = None
            if self.pending is None and self.ticks % 4 == 0:
                self.pending = self.pool.submit(_run_snapshot, case)

        def label(self, row):
            if row["stage"] == "STUDIO_REVISION":
                return f"{_STUDIO_NAMES[row['producer']]} · Model revision {row['revision'][:12]}"
            if row["stage"] == "STUDIO":
                return (f"{_STUDIO_NAMES[row['producer']]} · {row['kind']} · {row['case_id']} · "
                        f"rev {row['revision'][:12]} · {row['run_id']}")
            stage = _STAGE_LABELS[row["stage"]]
            source = {DIRECT_HISTORY_STATE: "Studio research trial",
                      PILOT_STATE: "Full-domain ULS pilot", PILOT_MODAL_STATE: "48-mode ULS screening",
                      FIVE_SECOND_STATE: "Five-second Kobe solver check",
                      coupled_wall_history.STATE: coupled_wall_history.LABEL,
                      **dict.fromkeys(core_wall_history.STATES, core_wall_history.LABEL),
                      **dict.fromkeys(FOUNDATION_STATES.values(), "32-support linear combination")}.get(row["state"], "Thesis GUI")
            label = row.get("case_label", row["case_id"])
            return f"{stage} · {label} · {row['state']} · {row['run_id']} ({source})"

        def fill(self, combo):
            from PySide6.QtCore import QSignalBlocker

            key = combo.currentData()
            with QSignalBlocker(combo):
                for index in range(combo.count() - 1, -1, -1):
                    data = combo.itemData(index)
                    if isinstance(data, str) and data.startswith("gui:"):
                        combo.removeItem(index)
                for run_key, row in self.rows.items():
                    combo.addItem(self.label(row), run_key)
                    combo.setItemData(combo.count() - 1, row["solver_status"], 3)
                if key in self.rows:
                    combo.setCurrentIndex(combo.findData(key))

    return LinkedRuns()


def _writer(window, case, edition, project_snapshot, belongs, log):
    from PySide6.QtCore import QTimer

    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="studio-exchange")
    pending = []
    last_snapshot = None
    debounce = QTimer(window)
    debounce.setSingleShot(True)
    debounce.setInterval(450)
    receipts = QTimer(window)
    receipts.setInterval(250)

    def snapshot():
        if isinstance(getattr(window, "_beam_review", None), Path) or not belongs():
            return None
        # Capture independent inputs while the native UI owns the model.
        return json.loads(json.dumps(project_snapshot(), allow_nan=False))

    def save():
        nonlocal last_snapshot
        try:
            project = snapshot()
            if project is not None and project != last_snapshot:
                last_snapshot = project
                pending.append(pool.submit(publish_revision, case, edition, project))
                receipts.start()
        except (ValueError, OSError, TypeError) as exc:
            log(f"Studio revision could not be shared: {exc}")

    def complete():
        nonlocal last_snapshot
        for task in pending[:]:
            if not task.done():
                continue
            pending.remove(task)
            try:
                task.result()
            except Exception as exc:
                last_snapshot = None
                log(f"Studio exchange could not publish the record: {exc}")
        if not pending:
            receipts.stop()

    debounce.timeout.connect(save)
    receipts.timeout.connect(complete)
    window.destroyed.connect(lambda *_: pool.shutdown(wait=False, cancel_futures=False))
    return debounce.start


def _result_controls(tabs, case, runs):
    from PySide6.QtCore import QSignalBlocker, Qt, QUrl
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import (
        QComboBox, QDialog, QHBoxLayout, QInputDialog, QLabel, QPlainTextEdit, QPushButton, QStackedWidget,
        QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    )
    from components.shared.component_transfer import HEIGHT_TABLES, component_figure, table_name
    from components.shared.member_actions import member_table_name

    page = QWidget(tabs)
    page.setObjectName("guiRunOutput")
    page.hide()
    layout = QVBoxLayout(page)
    status = QLabel(page)
    status.setTextFormat(Qt.TextFormat.PlainText)
    status.setWordWrap(True)
    layout.addWidget(status)
    bar = QHBoxLayout()
    files = QComboBox(page)
    files.setObjectName("guiRunArtifacts")
    files.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    files.setMinimumContentsLength(24)
    open_file = QPushButton("Open full file", page)
    diagrams = QPushButton("Diagrams…", page)
    diagrams.setVisible(False)
    bar.addWidget(files, 1)
    bar.addWidget(open_file)
    bar.addWidget(diagrams)
    layout.addLayout(bar)
    stack = QStackedWidget(page)
    note = QPlainTextEdit(stack)
    note.setReadOnly(True)
    table = QTableWidget(stack)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    stack.addWidget(note)
    stack.addWidget(table)
    layout.addWidget(stack, 1)
    selection = None
    digest = None

    def path_for_selection():
        row = runs.get(selection)
        path = files.currentData()
        if row is None or path is None:
            return None
        chosen = Path(path)
        if chosen not in native_run_artifacts(case, row, verify=chosen):
            raise ValueError("The recorded output changed since it was listed.")
        return chosen

    def preview():
        open_file.setEnabled(False)
        diagrams.setVisible(False)
        stack.setCurrentWidget(note)
        try:
            path = path_for_selection()
            if path is None:
                note.setPlainText("No verified result file is selected.")
                return
            open_file.setEnabled(True)
            diagrams.setVisible(member_table_name(path.name) or table_name(path.name) in HEIGHT_TABLES)
            if path.suffix.casefold() not in (".csv", ".json", ".txt", ".log"):
                note.setPlainText(f"{path.name}\nUse Open full file to view this output.")
                return
            content, clipped = read_result_preview(path)
            files.setToolTip("Preview is limited. Open full file for all values." if clipped else path.name)
            if isinstance(content, list):
                headings = content[0][:32] if content else []
                table.clear()
                table.setColumnCount(len(headings))
                table.setHorizontalHeaderLabels(headings)
                table.setRowCount(max(0, len(content) - 1))
                for row, values in enumerate(content[1:]):
                    for column, value in enumerate(values[:len(headings)]):
                        table.setItem(row, column, QTableWidgetItem(value))
                stack.setCurrentWidget(table)
            else:
                note.setPlainText(content + ("\n\nPreview limited. Open full file for all values." if clipped else ""))
        except (OSError, ValueError, KeyError, TypeError) as error:
            note.setPlainText(str(error))

    def show(key):
        nonlocal selection, digest
        row = runs.get(key)
        if row is None:
            selection = digest = None
            index = tabs.indexOf(page)
            if index >= 0:
                tabs.removeTab(index)
            page.hide()
            with QSignalBlocker(files):
                files.clear()
            preview()
            return False
        if key != selection or row["manifest_sha256"] != digest:
            selection, digest = key, row["manifest_sha256"]
            label = f"{runs.label(row)} · {row['solver_status']} · {row['units']}"
            try:
                paths = native_run_artifacts(case, row, verify=False)
            except (OSError, ValueError, KeyError, TypeError) as error:
                paths = ()
                label += f"\n{error}"
            status.setText(label)
            with QSignalBlocker(files):
                files.clear()
                for path in paths:
                    files.addItem(path.name, str(path))
                if paths:
                    if row["state"] in MODEL_CHECK_PREVIEWS:
                        filename, _ = MODEL_CHECK_PREVIEWS[row["state"]]
                        index = next((i for i, path in enumerate(paths) if path.name == filename), 0)
                    elif row["state"] in FOUNDATION_STATES.values():
                        index = next((i for i, path in enumerate(paths)
                                      if path.name == row["case_id"] + ".csv"), 0)
                    elif row["state"] in (PILOT_STATE, PILOT_MODAL_STATE):
                        index = next((i for i, path in enumerate(paths) if path.name.endswith("_Comparison.csv")), 0)
                    elif row["state"] == FIVE_SECOND_STATE:
                        index = next((i for i, path in enumerate(paths) if path.name == FIVE_SECOND_METRICS), 0)
                    elif row["state"] in (coupled_wall_history.STATE, *core_wall_history.STATES):
                        wall = core_wall_history if row["state"] in core_wall_history.STATES else coupled_wall_history
                        index = next((i for i, path in enumerate(paths)
                                      if path.name == wall.METRICS), 0)
                    else:
                        index = next((i for i, path in enumerate(paths)
                                      if path.parent.name == "02_RESULTS" or path.suffix == ".csv"), 0)
                    files.setCurrentIndex(index)
            preview()
        if tabs.indexOf(page) < 0:
            tabs.addTab(page, "Run outputs")
        tabs.setCurrentWidget(page)
        return True

    def on_runs_changed():
        if selection is not None:
            show(selection)

    def open_full():
        try:
            path = path_for_selection()
            if path is not None:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        except (OSError, ValueError, KeyError, TypeError) as error:
            status.setText(str(error))

    def show_diagrams():
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

        try:
            path = path_for_selection()
            if path is None:
                return
            if member_table_name(path.name):
                from components.ui.plot_utilities import frame_action_figure

                member, confirmed = QInputDialog.getText(page, "Native member diagrams", "ETABS source frame ID")
                if not confirmed or not member.strip():
                    return
                figure = frame_action_figure(path, member.strip())
            else:
                figure = component_figure(path)
        except (OSError, ValueError, KeyError, TypeError) as error:
            status.setText(str(error))
            return
        plots = QDialog(page)
        plots.setWindowTitle("OpenSees diagrams")
        plot_layout = QVBoxLayout(plots)
        plot_layout.addWidget(FigureCanvasQTAgg(figure))
        plots.resize(930, 660)
        plots.exec()

    files.currentIndexChanged.connect(lambda *_: preview())
    open_file.clicked.connect(open_full)
    diagrams.clicked.connect(show_diagrams)
    # Receiver-scoped connection keeps the polling process independent of dialogs.
    from PySide6.QtCore import QObject, Slot

    class PageUpdates(QObject):
        @Slot()
        def refresh(self):
            on_runs_changed()

    updates = PageUpdates(page)
    runs.changed.connect(updates.refresh)
    return show


def _ogunc_controls(window, case, runs):
    from PySide6.QtCore import QSignalBlocker
    from PySide6.QtWidgets import QDockWidget

    controller = window.results_view
    combo = controller.case_combo
    dock = window.findChild(QDockWidget, "resultsDock")
    show = _result_controls(controller.panel._tabs, case, runs)
    original_refresh = controller.refresh_case_combo

    def fill():
        runs.fill(combo)
        combo.setEnabled(bool(combo.count()))

    def select(key):
        if runs.get(key) is None:
            show(None)
            controller._refresh_step_buttons()
            return
        if controller._results.latest is not None:
            controller._results.latest = None
            controller._back_to_model()
            controller.panel.show_results(None, controller._vm.project)
            controller.refresh_reactions()
            controller._shell.refresh_actions()
        show(key)
        with QSignalBlocker(combo):
            combo.setCurrentIndex(combo.findData(key))
        controller.step_back.setEnabled(False)
        controller.step_forward.setEnabled(False)
        controller.step_label.clear()
        dock.show()
        dock.raise_()

    def refresh():
        show(None)
        original_refresh()
        fill()

    controller.refresh_case_combo = refresh
    combo.currentIndexChanged.connect(lambda _: select(combo.currentData()))
    runs.changed.connect(fill)
    fill()
    return select


def _ogunc_dialog_hooks(analysis, results_view):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialogButtonBox, QInputDialog, QListWidgetItem

    original_pick = results_view.ResultsViewController.pick

    class AnalysisCases(analysis.AnalysisCaseManagerDialog):
        def __init__(self, vm, parent=None):
            self._linked = getattr(parent, "_gui_runs", None)
            super().__init__(vm, parent)
            if self._linked is not None:
                buttons = self.findChild(QDialogButtonBox)
                self._view_outputs = buttons.addButton("View results", QDialogButtonBox.ButtonRole.ActionRole)
                self._view_outputs.clicked.connect(self._open_linked)
                self._list.itemDoubleClicked.connect(lambda _: self._open_linked())
                self._linked.changed.connect(self._refresh_list)
                self._on_row_changed(self._list.currentRow())
                self.finished.connect(self.deleteLater)

        def _refresh_list(self):
            previous = self._linked_key()
            super()._refresh_list()
            if self._linked is None or self._renaming:
                return
            parent = self.parentWidget()
            stages = getattr(parent, "_gui_stages", {})
            entries = [(f"stage:{stage}", _stage_title(stage, label), _stage_action(f"stage:{stage}"))
                       for stage, label in stages.items() if self._linked.current()]
            entries.extend((key, self._linked.label(row), row["solver_status"])
                           for key, row in self._linked.rows.items())
            for key, label, tip in entries:
                entry = QListWidgetItem(label)
                entry.setData(Qt.ItemDataRole.UserRole, key)
                entry.setToolTip(tip)
                self._list.addItem(entry)
                if key == previous:
                    self._list.setCurrentItem(entry)
            if self._list.currentRow() < 0 and self._list.count():
                self._list.setCurrentRow(0)

        def _linked_key(self):
            item = self._list.currentItem()
            key = item.data(Qt.ItemDataRole.UserRole) if item else None
            return key if isinstance(key, str) and key.startswith(("gui:", "stage:")) else None

        def _on_row_changed(self, row):
            key = self._linked_key()
            if key is None:
                super()._on_row_changed(row)
            saved = key is not None
            self._scroll.setVisible(not saved)
            self._apply_btn.setEnabled(not saved)
            self._rename_btn.setEnabled(not saved)
            self._delete_btn.setEnabled(not saved)
            if hasattr(self, "_view_outputs"):
                self._view_outputs.setVisible(saved)
                self._view_outputs.setText(_stage_action(key))
            if saved:
                stage = key.startswith("stage:")
                direct = key == f"stage:{DIRECT_HISTORY}"
                combinations = key == f"stage:{_NBC_COMBINATIONS}"
                slab = key == f"stage:{SLAB_TRANSFER_ACTION}"
                layout = key == f"stage:{outrigger.ACTION}"
                wall_sets_stage = key == f"stage:{wall_sets_ui.ACTION}"
                sequence_stage = key == f"stage:{sequence_ui.ACTION}"
                coverage_stage = key == f"stage:{nbc_coverage_ui.ACTION}"
                nbc_reference = _NBC_REFERENCE_MODULES.get(key.removeprefix("stage:")) if stage else None
                kind = ("Native OpenSeesPy research trial" if direct else
                        "NBC 105:2025 linear design combinations" if combinations else
                        "Assembly load-transfer review" if slab else outrigger.LABEL if layout else
                        wall_sets_ui.LABEL if wall_sets_stage else sequence_ui.LABEL if sequence_stage else nbc_coverage_ui.LABEL if coverage_stage else
                        "NBC 105:2025 reference" if nbc_reference else "Linked GUI analysis")
                self._type_label.setText(kind if stage else "Saved analysis run")
                record = self._linked.get(key)
                if record:
                    self._message.show_message(f"{record['solver_status']} · {record['units']}")
                elif direct:
                    self._message.show_message("Taylor trial · 20 Maxwell links for M2 or M4, 40 for M6.")
                elif combinations:
                    self._message.show_message("Reviews ESM and MRSM factors for this converted model.")
                elif slab:
                    self._message.show_message("Inspect floor grids, rigid diaphragm assignments and vertical loads. "
                                               "Check the 10% flexibility limit separately (NBC 105 §2.2.4 D).")
                elif layout:
                    self._message.show_message("Move the Storey 13 outrigger and configure belt and cap trusses.")
                elif coverage_stage:
                    self._message.show_message("Every indexed NBC 105:2025 section with its test and open mandatory gates. Nothing here is a compliance approval.")
                elif sequence_stage:
                    self._message.show_message("Run order with saved runs and blocked stages: gravity, modal, ESM, MRSM, linear and nonlinear time history.")
                elif wall_sets_stage:
                    self._message.show_message("Choose nonlinear or elastic modelling for wall piers, spandrels and coupling-beam sets.")
                elif nbc_reference:
                    self._message.show_message(nbc_reference.STUDIO_DESCRIPTION)
                elif stage:
                    self._message.show_message("Opens the thesis analysis form for this assembled model.")

        def _open_linked(self):
            key = self._linked_key()
            if key and key.startswith("stage:"):
                self.parentWidget()._open_gui_stage(key.removeprefix("stage:"))
                return
            if key is not None and self._linked.get(key):
                show = self.parentWidget()._show_gui_run
                self.accept()
                show(key)

    def pick(controller):
        window = controller._window
        runs = getattr(window, "_gui_runs", None)
        if runs is None or not runs.rows or not runs.current():
            return original_pick(controller)
        choices = dict(controller._results.choices(controller._vm.project))
        choices.update((runs.label(row), key) for key, row in runs.rows.items())
        label, accepted = QInputDialog.getItem(window, "Show Results Of", "Results:", list(choices), 0, False)
        if accepted:
            key = choices[label]
            if key in runs.rows:
                window._show_gui_run(key)
            else:
                controller.show_results_of(key)

    analysis.AnalysisCaseManagerDialog = AnalysisCases
    results_view.ResultsViewController.pick = pick


def _tcl_case_picker(dialog, runs, *, show, selected=None):
    from PySide6.QtCore import QObject, Slot
    from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel

    box = QComboBox(dialog)
    box.setObjectName("guiAnalysisCase")
    box.addItem("Select a saved GUI run", None)
    box.setMinimumContentsLength(27)
    row = QHBoxLayout()
    label = QLabel("Saved analysis case", dialog)
    label.setBuddy(box)
    row.addWidget(label)
    row.addWidget(box, 1)

    box.currentIndexChanged.connect(lambda _: show(box.currentData()))
    dialog.layout().insertLayout(1, row)

    def refresh():
        runs.fill(box)
        box.setEnabled(box.count() > 1 and runs.current())

    # Bind to a dialog-owned receiver so closed dialogs do not retain subscriptions.
    class PickerUpdates(QObject):
        @Slot()
        def update(self):
            refresh()

    updates = PickerUpdates(dialog)
    runs.changed.connect(updates.update)
    refresh()
    if selected is not None:
        index = box.findData(selected)
        if index >= 0:
            box.setCurrentIndex(index)


def _ogunc(case, project, *, live_progress=False):
    from PySide6.QtCore import QTimer
    from opensees_studio import __version__, app
    from opensees_studio.views.controllers import analysis, results_view
    from opensees_studio.views.docks.model_explorer import ModelExplorer

    if __version__ not in ("0.0.93", "0.0.94"):
        raise ValueError("Use ogunc OpenSees Studio 0.0.93 or 0.0.94 for linked projects.")
    _ogunc_dialog_hooks(analysis, results_view)
    _install_ogunc_run_routes(analysis.AnalysisController)
    _ogunc_combination_tree(ModelExplorer)
    original = app._build_window

    def build(qapp, splash, stages):
        window = original(qapp, splash, stages)
        # Both releases can read the wheel accumulator before the first zoom.
        if not hasattr(window._canvas, "_wheel_delta"):
            window._canvas._wheel_delta = 0
        etabs_grid_display.install_portable_origin(window._canvas._renderer, case)
        if not window.files.open_project(project):
            raise ValueError("Ogunc Studio did not load the linked project.")
        window.setWindowTitle(f"OpenSees Studio · {project.name}")

        initial = window._vm.project

        def belongs():
            return window._vm.project is initial

        def snapshot():
            return initial.model_dump(mode="json", by_alias=True)

        window._gui_runs = _linked_runs(window, case, belongs)
        window._is_thesis_review = lambda: "Linked analysis and results:" in (
            getattr(getattr(window._vm.project, "meta", None), "description", "") or "")
        window._gui_stages = _ANALYSIS_ACTIONS if case.can_launch_analyses else _REFERENCE_ACTIONS
        window._open_gui_stage = lambda stage: _open_gui_stage(
            window, case, window._gui_runs, stage, edition="openseespy")
        window._show_gui_run = _ogunc_controls(window, case, window._gui_runs)
        save = _writer(window, case, "openseespy", snapshot, belongs,
                       window.results_view._shell.log)
        window._vm.modelMutated.connect(save)
        original_save = window._vm.save

        def save_project(*args, **kwargs):
            saved = original_save(*args, **kwargs)
            save()
            return saved

        window._vm.save = save_project
        original_run = window._runner.run_cases

        def run(model, analyses, *args, **kwargs):
            if model is window._vm.project and _route_bound_run(window):
                return None
            return original_run(model, analyses, *args, **kwargs)

        window._runner.run_cases = run
        window._thesis_edition = "openseespy"
        from components.ui.studio_line_beams import is_beam_view
        window._beam_review = project if _net_review(project, case) or is_beam_view(project) else None
        _analysis_dock(window, case)
        if live_progress:
            QTimer.singleShot(0, lambda: _show_live_nltha(window, case, window._gui_runs))
        return window

    app._build_window = build
    return app.run([sys.argv[0]])


def _ogunc_combination_tree(explorer):
    """List the load combinations in the model tree. Studio 0.0.93 shows them only in its Define menu.

    [REF docs/source/components/ui/opensees_studio_native.py.md]
    """
    from PySide6.QtWidgets import QTreeWidgetItem

    original = explorer.refresh

    def refresh(self, project):
        original(self, project)
        from components.ui.studio_member_groups import explorer_groups
        explorer_groups(self, project)
        branch = getattr(self, "_thesis_combinations", None)
        if branch is None:
            branch = self._thesis_combinations = QTreeWidgetItem(["Combinations"])
            self.addTopLevelItem(branch)
        branch.takeChildren()
        rows = project.combinations if project is not None else []
        branch.setText(0, f"Combinations ({len(rows)})")
        names = {case.id: case.name for case in project.analyses} if rows else {}
        for row in rows:
            # Rows carry no id, so Studio's own click handlers leave them alone.
            item = QTreeWidgetItem(branch, [f"{row.id} · {row.name} ({row.combination_type})"])
            item.setToolTip(0, "\n".join(f"{term.factor:g} × " + (names.get(term.ref_id, "?") if term.source == "case"
                                                                  else f"combination {term.ref_id}") for term in row.terms))

    explorer.refresh = refresh


def _tcl_fvd_material_tree(tree, project):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTreeWidgetItem

    root = tree.topLevelItem(0)
    materials = next((root.child(i) for i in range(root.childCount())
                      if root.child(i).data(0, Qt.UserRole) == ("materials", None)), None)
    dampers = [e for e in project.elements.values()
               if e.kind == "damper" and e.device.get("type", "damper_viscous") == "damper_viscous"]
    if materials is None:
        return
    reference = project.settings.get("thesis_fvd_reference")
    if reference:
        item = QTreeWidgetItem(materials, ["FVD reference size · ViscousDamper (not used in this layout)"])
        item.setToolTip(0, f"K = {reference['K']:g} kN/m\nCd = {reference['Cd']:g} kN/(m/s)^α\nα = {reference['alpha']:g}")
    if not dampers:
        return
    labels = project.settings.get("thesis_fvd_labels", {})
    branch = QTreeWidgetItem(materials, [f"FVD · ViscousDamper ({len(dampers)})"])
    branch.setToolTip(0, "Maxwell material properties are stored on each damper element.")
    for e in sorted(dampers, key=lambda e: e.tag):
        name = labels.get(str(e.tag), "FVD")
        item = QTreeWidgetItem(branch, [f"{name} · #{e.tag}"])
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
        details = (f"{name} = {e.device[key]} {unit}".rstrip()
                   for name, key, unit in (("K", "k_el", "kN/mm"), ("Cd", "cd", "kN/(mm/s)^α"), ("α", "alpha", ""))
                   if key in e.device)
        item.setToolTip(0, "\n".join(details))
    materials.setExpanded(True)
    branch.setExpanded(True)


def _tcl_input_tree(tree, project):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTreeWidgetItem

    root = tree.topLevelItem(0)
    loads = next((root.child(i) for i in range(root.childCount())
                  if root.child(i).data(0, Qt.UserRole) == ("loads", None)), None)
    if loads is None:
        return
    motion = project.ground_motions
    entries = project.settings.get("thesis_excitation_patterns", [])
    if project.cases or motion:
        series = QTreeWidgetItem(loads, [f"Time Series ({bool(project.cases) + len(motion)})"])
        if project.cases:
            QTreeWidgetItem(series, ["Static load ramp · Linear"])
        for record in motion.values():
            item = QTreeWidgetItem(series, [f"{record.name} · Path"])
            item.setToolTip(0, f"{record.npts} samples · Δt {record.dt:g} s · Acc(g)")
    if entries:
        patterns = QTreeWidgetItem(loads, [f"Uniform excitation patterns ({len(entries)})"])
        for entry in entries:
            if entry["accel_series_id"] - 1 in motion:
                QTreeWidgetItem(patterns, [entry["name"]])


def _sumonrh(case, project, *, live_progress=False):
    from app import icons, theme
    from app.mainwindow import MainWindow
    from app.results import ResultsDialog
    from app.version import APP_VERSION
    from PySide6.QtWidgets import QApplication, QPushButton

    if APP_VERSION not in ("1.0.34-alpha", "1.0.36-alpha"):
        raise ValueError("Use sumonrh OpenSees Studio 1.0.34-alpha or 1.0.36-alpha for linked projects.")

    class LinkedWindow(MainWindow):
        def activate_selection(self):
            from components.ui.studio_member_groups import isolate_tcl
            if isolate_tcl(self.viewport):
                self._status(f"Showing only {len(self.viewport.sel_elements)} selected elements")
                return
            super().activate_selection()

        def _tree_clicked(self, item, col):
            from PySide6.QtCore import Qt
            data = item.data(0, Qt.UserRole)
            if data and data[0] == "section" and data[1] is not None:
                self.activate_all()
                self._select_elements_using("section", data[1])
                return
            super()._tree_clicked(item, col)

        def check_model(self):
            from PySide6.QtWidgets import QMessageBox
            if not getattr(self, "_gui_runs", None) or not self._gui_runs.current():
                return super().check_model()
            errors, warnings, masters = _tcl_check(self.project, case)
            for finding in errors + warnings:
                self._log(finding)
            message = (f"Studio geometry · {len(errors)} errors · {len(warnings)} warnings\n"
                       f"{len(masters)} retained diaphragm nodes verified against the export.\n"
                       "Use Direct OpenSeesPy → Model & readiness for solver inputs.\n")
            show = QMessageBox.warning if errors or warnings else QMessageBox.information
            show(self, "Model check", message + "\n".join((errors + warnings)[:8]))

        def _refresh_tree(self):
            super()._refresh_tree()
            _tcl_fvd_material_tree(self.tree, self.project)
            if self.project.settings.get("thesis_load_inputs"):
                _tcl_input_tree(self.tree, self.project)

        def _commit(self, label):
            super()._commit(label)
            writer = getattr(self, "_exchange_writer", None)
            if writer is not None:
                writer()

        def _adopt(self, project_state):
            super()._adopt(project_state)
            writer = getattr(self, "_exchange_writer", None)
            if writer is not None:
                writer()

        def file_save(self):
            super().file_save()
            writer = getattr(self, "_exchange_writer", None)
            if writer is not None:
                writer()

        def file_save_as(self):
            super().file_save_as()
            writer = getattr(self, "_exchange_writer", None)
            if writer is not None:
                writer()

        def run_analysis_control(self):
            if not _route_bound_run(self):
                return super().run_analysis_control()

        def run_static(self):
            if not _route_bound_run(self):
                return super().run_static()

        def run_modal(self):
            if not _route_bound_run(self, "MODAL"):
                return super().run_modal()

        def combinations(self, add_new=False):
            if not _route_bound_run(self, _NBC_COMBINATIONS):
                return super().combinations(add_new)

        def define_time_history(self):
            if not _open_tcl_gui_history(self, case, getattr(self, "_gui_runs", None)):
                return super().define_time_history()

        def run_time_history(self):
            if not _open_tcl_gui_history(self, case, getattr(self, "_gui_runs", None), allow_direct=True):
                return super().run_time_history()

        def _open_linked_spectrum(self):
            runs = getattr(self, "_gui_runs", None)
            if runs is None or not runs.current() or not case.can_launch_analyses:
                return False
            _open_gui_stage(self, case, runs, "MRSM")
            return True

        def define_response_spectrum(self):
            if not self._open_linked_spectrum():
                return super().define_response_spectrum()

        def show_response_spectrum_results(self):
            key = _latest_stage_result_key(getattr(self, "_gui_runs", None), _MRSM_FOLDERS)
            if self.response_spectrum_results is not None or key is None:
                return super().show_response_spectrum_results()
            return self._show_results_dialog(selected=key)

        def show_time_history_results(self):
            key = _tcl_history_result_key(getattr(self, "_gui_runs", None))
            if self.time_history_results is not None or key is None:
                return super().show_time_history_results()
            return self._show_results_dialog(selected=key)

        def _update_linked_results_actions(self):
            runs = getattr(self, "_gui_runs", None)
            self.a_time_history_results.setEnabled(
                self.time_history_results is not None or _tcl_history_result_key(runs) is not None
            )
            self.a_spectrum_results.setEnabled(
                self.response_spectrum_results is not None
                or _latest_stage_result_key(runs, _MRSM_FOLDERS) is not None
            )

        def _clear_results(self):
            super()._clear_results()
            if hasattr(self, "_gui_runs"):
                self._update_linked_results_actions()

        def _run_analysis(self, kind, config, title, on_finished):
            if kind == "time_history" and _open_tcl_gui_history(
                    self, case, getattr(self, "_gui_runs", None), allow_direct=True):
                return
            if kind == "response_spectrum" and self._open_linked_spectrum():
                return
            if _route_bound_run(self, "MODAL" if kind == "modal" else None):
                return
            return super()._run_analysis(kind, config, title, on_finished)

        def _show_results_dialog(self, selected=None):
            runs = getattr(self, "_gui_runs", None)
            if runs is None or not runs.rows or not runs.current():
                return super()._show_results_dialog()
            dlg = ResultsDialog(self.project, self.static_results, self.modal_results,
                                self.results_scenario, self)
            dlg.plotStatic.connect(self._plot_static)
            dlg.plotMode.connect(self._plot_mode)
            show = _result_controls(dlg.tabs, case, runs)
            native_actions = [button for button in dlg.findChildren(QPushButton)
                              if button.text() in ("Export CSV…", "Show deformed shape", "Animate mode shape")]

            def sync_native_actions(_index):
                page = dlg.tabs.currentWidget()
                enabled = page is not None and page.objectName() != "guiRunOutput"
                for button in native_actions:
                    button.setEnabled(enabled)

            dlg.tabs.currentChanged.connect(sync_native_actions)
            sync_native_actions(dlg.tabs.currentIndex())
            _tcl_case_picker(dlg, runs, show=show, selected=selected)
            dlg.exec()
            dlg.deleteLater()

    qt = QApplication([sys.argv[0]])
    qt.setApplicationName("OpenSees Studio")
    qt.setOrganizationName("OpenSees Studio")
    theme.apply_theme(qt)
    qt.setWindowIcon(icons.app_icon())
    window = LinkedWindow()
    etabs_grid_display.install_tcl_grid(window.viewport)
    # Open the load-heavy review with an uncluttered viewport. The native
    # Show Loads action and the load-case display controls still show vectors.
    window.a_loads_visible.setChecked(False)
    window.viewport.set_show(show_loads=False)
    window.show()
    window.open_path(str(project))
    window.a_nodes_visible.setChecked(False)
    window.viewport.set_show(show_nodes=False)
    if window.project.title != json.loads(project.read_bytes())["title"]:
        raise ValueError("Tcl-capable Studio did not load the linked project.")
    window.setWindowTitle(f"OpenSees Studio · {project.name}")

    initial = window.project

    def belongs():
        return window.project is initial

    window._gui_runs = _linked_runs(window, case, belongs)
    window._is_thesis_review = lambda: bool(window.project.settings.get("thesis_linked_analysis_results"))
    window._gui_stages = _ANALYSIS_ACTIONS if case.can_launch_analyses else _REFERENCE_ACTIONS
    window._open_gui_stage = lambda stage: _open_gui_stage(window, case, window._gui_runs, stage, edition="tcl")
    window._exchange_writer = _writer(window, case, "tcl", initial.to_dict, belongs, window._log)
    window._thesis_edition = "tcl"
    from components.ui.studio_line_beams import is_beam_view
    window._beam_review = project if _net_review(project, case) or is_beam_view(project) else None
    _analysis_dock(window, case)

    window._gui_runs.changed.connect(window._update_linked_results_actions)
    window._update_linked_results_actions()
    if live_progress:
        _show_live_nltha(window, case, window._gui_runs)
    return qt.exec()


def main(argv=None):
    """Launch one source edition with GUI runs in its Analysis and Results controls.

    [REF docs/source/components/ui/opensees_studio_native.py.md]
    """
    arguments = sys.argv[1:] if argv is None else argv
    if arguments and arguments[0] == "--linear-combinations":
        parser = argparse.ArgumentParser(description=LINEAR_COMBINATIONS_LABEL)
        parser.add_argument("--linear-combinations", type=Path, required=True, metavar="EXPORT")
        parser.add_argument("--expected-source", nargs=3, required=True)
        args = parser.parse_args(arguments)
        case = load_case(args.linear_combinations)
        if tuple(args.expected_source) != tuple(value or "" for value in case_fingerprints(case)):
            parser.error("The selected assembly changed. Reopen its current export.")
        from PySide6.QtWidgets import QApplication

        app = QApplication([sys.argv[0]])
        app.setApplicationName(LINEAR_COMBINATIONS_LABEL)
        _show_linear_combinations(None, case)
        return 0

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", choices=("openseespy", "tcl"), required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--export", type=Path, required=True)
    parser.add_argument("--model-sha256", required=True)
    parser.add_argument("--live-progress", action="store_true", help="Open the live nonlinear progress panel")
    args = parser.parse_args(arguments)
    case, project = _load_link(args)
    _add_source_paths(args.source, args.edition)
    run = _ogunc if args.edition == "openseespy" else _sumonrh
    return run(case, project, live_progress=args.live_progress)


if __name__ == "__main__":
    raise SystemExit(main())
