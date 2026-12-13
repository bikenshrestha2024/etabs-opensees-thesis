"""Show thesis analysis runs inside the original Studio desktop applications.

[REF docs/source/components/ui/opensees_studio_native.py.md]
"""
from __future__ import annotations

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys

from components.inputs.export_mirror import require_unlinked_export_path
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_runs import STAGES, matching_saved_runs, native_run_artifacts
from components.inputs.output_layout import canonical_stage_folder


_PREVIEW_BYTES = 196_608
_STAGE_LABELS = {canonical_stage_folder(stage): name for stage, name in STAGES.items()}


def _add_source_paths(source, edition):
    root = source / "src" if edition == "openseespy" else source
    extras = source / ".thesis-deps"
    paths = [str(root)]
    if extras.is_dir():
        paths.append(str(extras))
    sys.path[:0] = paths
    os.environ["PYTHONPATH"] = os.pathsep.join(paths)


def _load_link(args):
    project_path = require_unlinked_export_path(args.project.expanduser().absolute())
    trace = require_unlinked_export_path(project_path.with_suffix(".materials.json"))
    evidence = json.loads(trace.read_bytes())
    case = load_case(args.export)
    if (case.model_sha256 != args.model_sha256 or evidence.get("model_sha256") != case.model_sha256
            or evidence.get("studio_project_sha256") != sha256_file(project_path)):
        raise ValueError("The Studio project and selected thesis assembly do not match. Open a fresh case review.")
    return case, project_path


def _run_snapshot(case):
    model = require_unlinked_export_path(case.model_path)
    config = require_unlinked_export_path(case.config_path)
    if sha256_file(model) != case.model_sha256 or sha256_file(config) != case.config_sha256:
        raise ValueError("The saved assembly changed. Open its current Studio review from Module 37.")
    return sorted(matching_saved_runs(case), key=lambda row: row["run_id"], reverse=True)


def _read_preview(path):
    path = require_unlinked_export_path(path)
    with path.open("rb") as stream:
        raw = stream.read(_PREVIEW_BYTES + 1)
    clipped = len(raw) > _PREVIEW_BYTES
    text = raw[:_PREVIEW_BYTES].decode("utf-8-sig", errors="replace")
    if path.suffix.casefold() == ".csv":
        rows = list(csv.reader(StringIO(text)))
        if clipped and rows:
            rows.pop()
        return rows[:251], clipped or len(rows) > 251
    if path.suffix.casefold() == ".json" and not clipped:
        try:
            text = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
        except ValueError:
            pass
    return text, clipped


def _install_panel(window, case, current_model, actions):
    from PySide6.QtCore import QSignalBlocker, QTimer, Qt, QUrl
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import (
        QComboBox, QDockWidget, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
        QStackedWidget, QTabWidget, QTableWidget, QTableWidgetItem, QTreeWidget,
        QTreeWidgetItem, QVBoxLayout, QWidget,
    )

    dock = QDockWidget("Thesis analysis and results", window)
    dock.setObjectName("thesisLinkedRunDock")
    tabs = QTabWidget(dock)
    dock.setWidget(tabs)
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)

    analysis = QWidget(tabs)
    analysis_layout = QVBoxLayout(analysis)
    source = QLabel(f"{case.root.name} · Assembly {case.model_sha256[:12]}", analysis)
    source.setToolTip(str(case.root))
    analysis_layout.addWidget(source)
    status = QLabel("Checking saved runs…", analysis)
    status.setWordWrap(True)
    analysis_layout.addWidget(status)
    cases = QTreeWidget(analysis)
    cases.setHeaderLabels(["Stage", "State", "Case", "Solver status"])
    cases.setRootIsDecorated(False)
    analysis_layout.addWidget(cases)
    view_results = QPushButton("Show selected run outputs", analysis)
    analysis_layout.addWidget(view_results)
    tabs.addTab(analysis, "Analysis")

    results = QWidget(tabs)
    results_layout = QVBoxLayout(results)
    run_status = QLabel("Select a saved analysis run.", results)
    run_status.setWordWrap(True)
    results_layout.addWidget(run_status)
    controls = QHBoxLayout()
    artifacts = QComboBox(results)
    artifacts.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    full_file = QPushButton("Open full file", results)
    controls.addWidget(artifacts, 1)
    controls.addWidget(full_file)
    results_layout.addLayout(controls)
    stack = QStackedWidget(results)
    text = QPlainTextEdit(stack)
    text.setReadOnly(True)
    table = QTableWidget(stack)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    stack.addWidget(text)
    stack.addWidget(table)
    results_layout.addWidget(stack, 1)
    tabs.addTab(results, "Results")

    runs = {}
    selection_id = None
    selection_manifest = None
    original_model = current_model()
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="thesis-studio-results")
    pending = None
    timer = QTimer(dock)
    ticks = 0

    def model_is_current():
        return current_model() == original_model

    def selected_path():
        if not model_is_current():
            raise ValueError("The Studio model was edited or replaced. Reopen the linked review for these results.")
        item = cases.currentItem()
        run = runs.get(item.data(0, Qt.ItemDataRole.UserRole)) if item else None
        path = artifacts.currentData()
        if run is None or path is None:
            return None
        chosen = Path(path)
        if chosen not in native_run_artifacts(case, run):
            raise ValueError("The saved output changed since it was listed.")
        return chosen

    def preview():
        full_file.setEnabled(False)
        stack.setCurrentWidget(text)
        try:
            path = selected_path()
            if path is None:
                text.setPlainText("Select a result file.")
                return
            full_file.setEnabled(True)
            if path.suffix.casefold() not in (".csv", ".json", ".txt", ".log"):
                text.setPlainText(f"{path.name}\nUse Open full file to view this artifact.")
                return
            content, clipped = _read_preview(path)
            artifacts.setToolTip("Preview is limited. Open full file for all values." if clipped else path.name)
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
                text.setPlainText(content + ("\n\nPreview limited. Open full file for all values." if clipped else ""))
        except (OSError, ValueError, KeyError, TypeError) as error:
            text.setPlainText(str(error))

    def select_run():
        nonlocal selection_id, selection_manifest
        item = cases.currentItem()
        key = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        run = runs.get(key)
        digest = run["manifest_sha256"] if run else None
        if key == selection_id and digest == selection_manifest:
            return
        selection_id, selection_manifest = key, digest
        label = "Select a saved analysis run."
        try:
            selection_paths = native_run_artifacts(case, run) if run else ()
            if run:
                label = f'{run["case_id"]} · {run["solver_status"]} · {run["units"]}'
        except (OSError, ValueError, KeyError, TypeError) as error:
            selection_paths = ()
            label = str(error)
        run_status.setText(label)
        with QSignalBlocker(artifacts):
            artifacts.clear()
            for path in selection_paths:
                artifacts.addItem(path.name, str(path))
            index = next((i for i, path in enumerate(selection_paths) if path.parent.name == "02_RESULTS"), 0)
            if selection_paths:
                artifacts.setCurrentIndex(index)
        preview()

    def update_rows(rows, message):
        if list(runs.values()) != rows:
            key = selection_id
            runs.clear()
            runs.update((row["run"], row) for row in rows)
            with QSignalBlocker(cases):
                cases.clear()
                selected_item = None
                for run, row in runs.items():
                    item = QTreeWidgetItem([_STAGE_LABELS[row["stage"]], row["state"],
                                            row["case_id"], row["solver_status"]])
                    item.setData(0, Qt.ItemDataRole.UserRole, run)
                    item.setToolTip(2, row["run_id"])
                    cases.addTopLevelItem(item)
                    if run == key:
                        selected_item = item
                cases.setCurrentItem(selected_item or cases.topLevelItem(0))
            select_run()
        status.setText(message)
        view_results.setEnabled(bool(runs))

    def refresh():
        nonlocal pending, ticks
        ticks += 1
        if not model_is_current():
            update_rows([], "The Studio model was edited or replaced. Reopen the linked review to see thesis runs.")
            return
        if pending is not None and pending.done():
            try:
                rows = pending.result()
                update_rows(rows, f"{len(rows)} saved thesis runs" if rows else
                            "No saved runs match this assembly. Results will appear here when the GUI saves them.")
            except (OSError, ValueError) as error:
                update_rows([], str(error))
            finally:
                pending = None
        if pending is None and ticks % 4 == 1:
            pending = pool.submit(_run_snapshot, case)

    def open_full():
        try:
            path = selected_path()
            if path is not None:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        except (OSError, ValueError, KeyError, TypeError) as error:
            run_status.setText(str(error))

    def show(index):
        tabs.setCurrentIndex(index)
        dock.show()
        dock.raise_()

    cases.currentItemChanged.connect(lambda *_: select_run())
    artifacts.currentIndexChanged.connect(lambda *_: preview())
    full_file.clicked.connect(open_full)
    view_results.clicked.connect(lambda: show(1))
    for index, action in enumerate(actions):
        action.triggered.connect(lambda _checked=False, index=index: show(index))
    timer.timeout.connect(refresh)
    dock.destroyed.connect(lambda *_: pool.shutdown(wait=False, cancel_futures=True))
    timer.start(1250)
    refresh()
    dock.show()
    return dock


def _tab_actions(parent):
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QStyle

    folder = parent.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView)
    return (QAction(folder, "Thesis runs", parent), QAction(folder, "Thesis results", parent))


def _ogunc(case, project):
    from opensees_studio import __version__, app
    from opensees_studio.core.combinations import model_fingerprint

    if __version__ != "0.0.93":
        raise ValueError("The linked ogunc adapter requires OpenSees Studio v0.0.93.")
    original = app._build_window

    def build(qapp, splash, stages):
        from opensees_studio.views import main_window
        from opensees_studio.views.ribbon.widget import RibbonGroup, RibbonItem

        ribbon_factory = main_window.build_ribbon_tabs

        def build_tabs(window):
            tabs = ribbon_factory(window)
            actions = _tab_actions(window)
            window._thesis_tab_actions = actions
            for tab_id, action in zip(("analyze", "results"), actions):
                tab = next(tab for tab in tabs if tab.id == tab_id)
                tab.groups.append(RibbonGroup("Thesis workflow", [RibbonItem(action=action, primary=True)]))
            return tabs

        main_window.build_ribbon_tabs = build_tabs
        try:
            window = original(qapp, splash, stages)
        finally:
            main_window.build_ribbon_tabs = ribbon_factory
        if not window.files.open_project(project):
            raise ValueError("Ogunc Studio did not load the linked project.")
        for key, action in zip(("analyze", "display"), window._thesis_tab_actions):
            window._menus[key].addAction(action)
        _install_panel(window, case,
                       lambda: model_fingerprint(window._vm.project) if window._vm.project else None,
                       window._thesis_tab_actions)
        window._ribbon.setCurrentTab("analyze")
        return window

    app._build_window = build
    return app.run([sys.argv[0]])


def _sumonrh(case, project):
    from app import icons, theme
    from app.mainwindow import MainWindow
    from app.version import APP_VERSION
    from PySide6.QtWidgets import QApplication

    if APP_VERSION != "1.0.34-alpha":
        raise ValueError("The linked Tcl adapter requires OpenSees Studio v1.0.34-alpha.")
    qt = QApplication([sys.argv[0]])
    qt.setApplicationName("OpenSees Studio")
    qt.setOrganizationName("OpenSees Studio")
    theme.apply_theme(qt)
    qt.setWindowIcon(icons.app_icon())
    window = MainWindow()
    window.show()
    window.open_path(str(project))
    if window.project.title != json.loads(project.read_bytes())["title"]:
        raise ValueError("Tcl-capable Studio did not load the linked project.")
    actions = _tab_actions(window)
    ribbon = window.ribbon
    pages = {ribbon.tabs.tabText(index): ribbon.stack.widget(index)
             for index in range(ribbon.tabs.count())}
    for name, action in zip(("Analysis", "Results"), actions):
        pages[name].add_group("Thesis workflow").add_large(action)

    def signature():
        return sha256(json.dumps(window.project.to_dict(), sort_keys=True).encode()).hexdigest()

    _install_panel(window, case, signature, actions)
    ribbon.set_current("Analysis")
    return qt.exec()


def main(argv=None):
    """Launch one source edition with a fingerprint-bound thesis run panel.

    [REF docs/source/components/ui/opensees_studio_native.py.md]
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", choices=("openseespy", "tcl"), required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--export", type=Path, required=True)
    parser.add_argument("--model-sha256", required=True)
    args = parser.parse_args(argv)
    case, project = _load_link(args)
    _add_source_paths(args.source, args.edition)
    run = _ogunc if args.edition == "openseespy" else _sumonrh
    return run(case, project)


if __name__ == "__main__":
    raise SystemExit(main())
