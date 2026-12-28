"""Inspect a saved thesis assembly using the OpenSees Studio viewport.

[REF docs/source/components/ui/opensees_studio_view.py.md]
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
from threading import Thread

from components.ui.opensees_studio_case import load_case


# Match assembly.build_complete_model and id_audit.export_id_audit element order.
_FIRST_ELEMENT_TAG = 100001
# The canonical builder restrains UZ, RX and RY on generated diaphragm masters.
_MASTER_RESTRAINTS = [False, False, True, True, True, False]


def _millimetres(xyz):
    point = tuple(x * 1000.0 for x in xyz)
    if not all(map(math.isfinite, point)):
        raise ValueError("An assembled node coordinate is outside the Studio display range.")
    return point


def _viewport_model(payload, beams=None):
    from app.model import BoundaryConstraint, Element, Node, Project

    project = Project()
    supports = payload.get("supports", {})
    for tag, xyz in payload["nodes"].items():
        flags = supports.get(tag, [0] * 6)
        project.nodes[int(tag)] = Node(int(tag), *_millimetres(xyz),
                                       support=[bool(flag) for flag in flags])

    masters = {}
    slave_masters = {}
    for index, group in enumerate(payload.get("diaphragms", []), start=1):
        tag = int(group["master_tag"])
        masters[tag] = group
        project.nodes[tag] = Node(tag, *_millimetres(group["master_xyz"]),
                                  support=_MASTER_RESTRAINTS.copy())
        slaves = [int(slave) for slave in group["slave_node_tags"]]
        project.constraints[index] = BoundaryConstraint(
            index, "rigid_diaphragm", master=tag, slaves=slaves, perp=3,
        )
        for slave in slaves:
            slave_masters.setdefault(slave, []).append(tag)

    records = {}
    tag = _FIRST_ELEMENT_TAG
    for family, display_kind in (("frames", "beam"), ("shells", "shell")):
        for record in payload[family]:
            if not (beams and family == "shells" and str(record["object"]) in beams["plan"]):
                project.elements[tag] = Element(
                    tag, kind=display_kind, nodes=[int(node) for node in record["nodes"]], mat=0, sec=0,
                )
                records[tag] = record
            tag += 1
    if beams:
        for tag, xyz in beams["nodes"].items():
            project.nodes[tag] = Node(tag, *_millimetres(xyz), support=[False] * 6)
        for part in beams["elements"]:
            if part["category"] in ("LINTEL_BEAM", "LINTEL_RIGID_LINK"):
                project.elements[part["tag"]] = Element(part["tag"], kind="beam", nodes=part["nodes"], mat=0, sec=0)
                records[part["tag"]] = part
    return project, records, masters, slave_masters


def _node_details(payload, tag, masters, slave_masters):
    key = str(tag)

    def pattern_loads(field):
        return {name: loads[key] for name, loads in payload.get(field, {}).items() if key in loads}

    details = {"OpenSees node tag": tag}
    if tag in masters:
        details.update({
            "Generated diaphragm master": masters[tag],
            "Builder restraints [UX, UY, UZ, RX, RY, RZ]": _MASTER_RESTRAINTS,
        })
    else:
        details.update({
            "Coordinates (m)": payload["nodes"][key],
            "Saved model restraints [UX, UY, UZ, RX, RY, RZ]": payload.get("supports", {}).get(key),
            "Diaphragm master tags": slave_masters.get(tag, []),
        })
    details.update({
        "Unfactored nodal forces and moments (kN, kN·m)": pattern_loads("unfactored_patterns"),
        "Saved gravity nodal forces and moments (kN, kN·m)": pattern_loads("gravity"),
        "Saved nodal mass (kN·s²/m)": payload.get("nodal_mass", {}).get(key),
    })
    return details


def _case_window(case, thesis_python=None):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QComboBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPlainTextEdit,
        QPushButton, QSplitter, QVBoxLayout, QWidget,
    )
    from app.viewport import Viewport

    from components.model.lintel_beam_hinge import coupling_beam_parts

    beams = coupling_beam_parts(case.payload, json.loads(case.config_path.read_bytes()))
    project, records, masters, slave_masters = _viewport_model(case.payload, beams)
    from components.ui.opensees_studio_fvd import check_fvd_integration, describe_fvd, load_fvd_overrides
    try:
        fvd_overrides = load_fvd_overrides(case.root)
    except (OSError, ValueError):
        fvd_overrides = {}
    fvd_check = check_fvd_integration(case.payload, fvd_overrides) if fvd_overrides else None
    window = QMainWindow()
    suffix = ""
    if fvd_check is not None:
        suffix = f" | FVD overrides: {fvd_check['devices']} ({'consistent' if fvd_check['ok'] else 'PROBLEMS: ' + str(len(fvd_check['problems']))})"
    window.setWindowTitle(f"OpenSees Studio | Read-only assembly | {case.root.name}{suffix}")
    window.resize(1420, 880)
    viewport = Viewport()
    viewport.setAcceptDrops(False)
    viewport.set_show(show_constraints=False, show_loads=False)
    viewport.set_project(project, fit=False)

    toolbar = window.addToolBar("Viewport")
    toolbar.addAction("Fit", lambda: viewport.fit())
    for view in ("Iso", "Top", "Front", "Right"):
        toolbar.addAction(view, lambda checked=False, name=view: viewport.set_view(name.lower()))
    toolbar.addSeparator()
    for label, setting, checked in (
        ("Nodes", "show_nodes", True),
        ("Restraints", "show_supports", True),
        ("Diaphragms", "show_constraints", False),
        ("Labels", "show_node_labels", False),
    ):
        action = toolbar.addAction(label)
        action.setCheckable(True)
        action.setChecked(checked)
        if setting == "show_node_labels" and len(project.nodes) > 900:
            action.setEnabled(False)
            action.setToolTip("Use the tag lookup for assemblies with more than 900 nodes.")
        action.toggled.connect(lambda enabled, key=setting: viewport.set_show(**{key: enabled}))
    toolbar.addSeparator()
    thesis_action = toolbar.addAction("Numbered workflow operations")
    thesis_action.setEnabled(thesis_python is not None)

    def open_thesis_module():
        root = Path(__file__).resolve().parents[2]
        try:
            child = subprocess.Popen(
                [str(thesis_python), str(root / "37_OPENSEES_STUDIO.py"),
                 "--export", str(case.root), "--model-sha256", case.model_sha256, "--operations"],
                cwd=root,
            )
        except OSError as error:
            window.statusBar().showMessage(f"Could not open the thesis module. {error}", 10000)
            return
        Thread(target=child.wait, daemon=True).start()

    thesis_action.triggered.connect(open_thesis_module)

    from components.ui import progress_board
    if case.root.name in progress_board.LAYOUTS:
        def open_progress():
            try:
                progress_board.start(case.root.parent, python=thesis_python)
            except OSError as error:
                window.statusBar().showMessage(f"Could not open the progress page. {error}", 10000)

        toolbar.addAction(progress_board.TITLE, open_progress)

        from components.nbc105 import slab550_setup as qa
        if case.root.parent.name == qa.STUDY:
            def review_trials(*_):
                try:
                    qa.show_trial(case.root.parent, case.root.name, case.model_sha256)
                except (KeyError, OSError, ValueError, TypeError) as error:
                    window.statusBar().showMessage(str(error), 10000)
            toolbar.addAction(qa.REVIEW_TITLE, review_trials)

    inspector = QWidget()
    layout = QVBoxLayout(inspector)
    heading = QLabel("Saved model assignments")
    heading.setStyleSheet("font-weight: bold;")
    layout.addWidget(heading)
    summary = QLabel(
        f"{len(project.nodes):,} nodes · {len(case.payload['frames']):,} frame segments · "
        f"{sum(e.kind == 'shell' for e in project.elements.values()):,} shell cells · "
        f"{len(beams['plan']) if beams else 0:,} coupling beams as beam elements · {len(masters):,} diaphragm masters"
    )
    summary.setWordWrap(True)
    layout.addWidget(summary)
    source = QLabel(f"Model SHA-256 {case.model_sha256}")
    source.setTextInteractionFlags(Qt.TextSelectableByMouse)
    source.setWordWrap(True)
    source.setToolTip(str(case.model_path))
    layout.addWidget(source)

    search = QHBoxLayout()
    kind = QComboBox()
    kind.addItems(["Node", "Element"])
    tag_input = QLineEdit(placeholderText="OpenSees tag")
    tag_input.setAccessibleName("OpenSees tag")
    select = QPushButton("Select")
    for widget in (kind, tag_input, select):
        search.addWidget(widget)
    layout.addLayout(search)

    details = QPlainTextEdit(readOnly=True)
    details.setAccessibleName("Saved model assignment details")
    layout.addWidget(details)

    def show_selection():
        node_tags, element_tags = viewport.sel_nodes, viewport.sel_elements
        if len(node_tags) == 1 and not element_tags:
            tag = next(iter(node_tags))
            values = _node_details(case.payload, tag, masters, slave_masters)
        elif len(element_tags) == 1 and not node_tags:
            tag = next(iter(element_tags))
            values = {"OpenSees element tag": tag, "Saved assignment (kN–m–s)": records[tag]}
            fvd = describe_fvd(records[tag], fvd_overrides)
            if fvd is not None:
                values["FVD device override"] = fvd
        else:
            details.setPlainText("Select one node or element to inspect its saved assignments.\n\n"
                                 "Restraint markers show saved model flags or diaphragm master restraints.\n"
                                 "Use the thesis workbench for analysis and results.")
            return
        details.setPlainText(json.dumps(values, ensure_ascii=False, indent=2))

    def select_by_tag():
        try:
            tag = int(tag_input.text())
        except ValueError:
            window.statusBar().showMessage("Enter an integer OpenSees tag.", 5000)
            return
        node_selected = kind.currentText() == "Node"
        collection = project.nodes if node_selected else project.elements
        if tag not in collection:
            window.statusBar().showMessage(f"{kind.currentText()} {tag} is absent from this assembly.", 5000)
            return
        select_tags = viewport.select_nodes if node_selected else viewport.select_elements
        select_tags([tag])

    viewport.selectionChanged.connect(show_selection)
    viewport.statusMessage.connect(window.statusBar().showMessage)
    select.clicked.connect(select_by_tag)
    tag_input.returnPressed.connect(select_by_tag)
    show_selection()

    splitter = QSplitter(Qt.Horizontal)
    splitter.addWidget(viewport)
    splitter.addWidget(inspector)
    splitter.setSizes([1000, 420])
    splitter.setStretchFactor(0, 1)
    window.setCentralWidget(splitter)
    window.statusBar().showMessage("Read-only case inspection")
    return window, viewport


def main(argv=None):
    """Open the selected assembly in Studio's native viewport.

    [REF docs/source/components/ui/opensees_studio_view.py.md]
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", required=True, type=Path)
    parser.add_argument("--model-sha256", help="Expected assembled model fingerprint")
    parser.add_argument("--thesis-python", type=Path, help="Interpreter for the linked thesis module")
    parser.add_argument("--screenshot", type=Path, help="Save a screenshot and exit")
    args = parser.parse_args(argv)

    try:
        case = load_case(args.export)
        if args.model_sha256 and args.model_sha256 != case.model_sha256:
            raise ValueError("The saved model changed. Reopen the case from the thesis workbench.")
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        from app import icons, theme
        app = QApplication(["OpenSees Studio Case Inspection"])
        theme.apply_theme(app)
        app.setWindowIcon(icons.app_icon())
        window, viewport = _case_window(case, args.thesis_python)
    except (ImportError, OSError, ValueError) as error:
        print(f"OpenSees Studio could not open the case. {error}", file=sys.stderr)
        return 1

    window.show()
    QTimer.singleShot(0, viewport.fit)
    if args.screenshot:
        def screenshot():
            if window.grab().save(str(args.screenshot)):
                app.quit()
            else:
                print(f"Could not save the screenshot to {args.screenshot}", file=sys.stderr)
                app.exit(1)

        QTimer.singleShot(500, screenshot)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
