"""Disjoint Studio member selections for the retained R90 layouts.
[REF docs/source/components/ui/studio_member_groups.py.md]
"""

from collections import Counter

FAMILIES = {
    "BEAM": "01 Beams",
    "COLUMN": "02 Columns",
    "BRACE": "03 Braces",
    "FVD": "04 FVD",
    "SHEAR WALL": "05 Shear walls",
    "COUPLING BEAM": "06 Coupling beams",
    "FLOOR": "07 Slabs",
}


def assign(project, evidence, headers):
    """Partition final Studio tags after replacement of FVD hosts.
    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    groups = {name: [] for name in FAMILIES.values()}
    found = Counter()
    seen = set()
    sections = {s["tag"]: s for s in project["sections"]}
    header = None
    for el, a in zip(project["elements"], evidence["element_assignments"], strict=True):
        tag = el["tag"]
        role = el["group"]
        if tag in seen or tag != a["studio_element"] or role not in FAMILIES:
            raise ValueError("Invalid Studio element identity or role")
        seen.add(tag)
        if role == "SHEAR WALL":
            if el["kind"] != "shell":
                raise ValueError("Expected shell panels for the core")
            source = str(a["source_object"])
            sections[el["sec"]]["name"] = "Shear walls · 600 mm"
            if source in headers:
                found[source] += 1
                role = "COUPLING BEAM"
                if header is None:
                    header = max(sections) + 1
                    new = dict(
                        sections[el["sec"]],
                        tag=header,
                        name="Coupling beams · 600 × 1500 mm",
                    )
                    project["sections"].append(new)
                    sections[header] = new
                el.update(sec=header, group=role)
                a["studio_section"] = header
        elif role == "FLOOR":
            sections[el["sec"]]["name"] = "Slabs · 140 mm"
        elif role == "FVD":
            if el["kind"] != "damper":
                raise ValueError("Expected a device at every FVD tag")
        a["selection_group"] = FAMILIES[role]
        groups[FAMILIES[role]].append(tag)
    if not headers or set(found) != set(headers):
        raise ValueError("Missing coupling beam shell objects")
    local = project.get("structure_groups", {})
    if any(
        n in groups or not set(tags).issubset(groups[FAMILIES["FVD"]])
        for n, tags in local.items()
    ):
        raise ValueError("Unexpected FVD location membership")
    # Keep local pairs, but put the seven family selectors first.
    project["structure_groups"] = {**{k: v for k, v in groups.items() if v}, **local}
    evidence["member_group_counts"] = {k: len(v) for k, v in groups.items()}


def isolate_tcl(view):
    """Use exact tags for an element-only selection. Preserve Studio's node mode.
    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    if not view.sel_elements or view.sel_nodes:
        return False
    elements = view.project.elements
    tags = set(view.sel_elements)
    if not tags.issubset(elements):
        raise ValueError("Reopen the saved project after changing its element tags")
    nodes = {n for t in tags for n in elements[t].nodes}
    view.hidden_elements = set(elements) - tags
    view.hidden_nodes = set(view.project.nodes) - nodes
    view._hover_node = view._hover_elem = None
    view.update()
    return True


def controls(window, layout):
    """Use each linked edition's native selection and display methods.
    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton

    tcl = window._thesis_edition == "tcl"
    initial = window.project if tcl else window._vm.project

    def current():
        obj = window.project if tcl else window._vm.project
        if obj is not initial:
            return {}
        return (
            obj.structure_groups if tcl else {g.name: g.element_ids for g in obj.groups}
        )

    groups = current()
    if not groups.get(FAMILIES["BEAM"]):
        return
    row = QHBoxLayout()
    selector = QComboBox()
    selector.setObjectName("ThesisMemberGroup")
    for name in FAMILIES.values():
        count = len(groups.get(name, ()))
        selector.addItem(f"{name[3:]} ({count:,})", name)
        if not count:
            selector.model().item(selector.count() - 1).setEnabled(False)
    row.addWidget(selector, 1)

    def show(mode):
        tags = set(current().get(selector.currentData(), ()))
        if not tags:
            window.statusBar().showMessage(
                "Reopen the linked layout to select this group."
            )
            return
        if tcl:
            window.activate_all()
            window.viewport.select_elements([] if mode == "All" else sorted(tags))
            if mode == "Only":
                window.activate_selection()
        else:
            window.viewport.show_all_objects()
            window._canvas.selection.set_selection(
                set(), set() if mode == "All" else tags
            )
            if mode == "Only":
                window.viewport.isolate_selected()
        window.statusBar().showMessage(
            "All members" if mode == "All" else selector.currentText()
        )

    for mode in ("Select", "Only", "All"):
        button = QPushButton(mode)
        button.setObjectName("ThesisMember" + mode)
        button.clicked.connect(lambda checked=False, mode=mode: show(mode))
        row.addWidget(button)
    layout.addWidget(QLabel("Member groups · element counts"))
    layout.addLayout(row)


def explorer_groups(tree, project):
    """Expose native project groups in the portable Studio model explorer.
    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    from PySide6.QtWidgets import QTreeWidgetItem

    branch = getattr(tree, "_thesis_members", None)
    if branch is None:
        branch = tree._thesis_members = QTreeWidgetItem(["Member groups"])
        tree.addTopLevelItem(branch)

        def pick(item, column):
            if item.parent() is branch:
                tree.picked.emit(
                    set(), set(tree._thesis_ids[branch.indexOfChild(item)])
                )

        tree.itemClicked.connect(pick)
    branch.takeChildren()
    groups = {g.name: g.element_ids for g in getattr(project, "groups", ())}
    tree._thesis_ids = []
    for name in FAMILIES.values():
        if groups.get(name):
            tree._thesis_ids.append(tuple(groups[name]))
            QTreeWidgetItem(branch, [f"{name[3:]} ({len(groups[name]):,})"])
    branch.setHidden(not tree._thesis_ids)
    branch.setText(0, f"Member groups ({len(tree._thesis_ids)})")
    branch.setExpanded(True)


def group_dialog(parent, case, open_project):
    """Read counts from both exported projects before offering a copyable selection.
    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    import json
    import tkinter as tk
    from tkinter import messagebox, ttk

    from components.shared.file_hashing import sha256_file

    folder = case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
    prefix = f"Linear_{case.root.name}_{case.model_sha256[:8]}_"
    try:
        selections = []
        for suffix in ("Tcl.ospj", "OpenSeesPy.osmodel"):
            path = max(folder.glob(prefix + "*_" + suffix), default=None)
            if path is None:
                raise ValueError("Save both Studio projects first.")
            meta = json.loads(path.with_suffix(".materials.json").read_bytes())
            if (
                meta["model_sha256"] != case.model_sha256
                or not meta.get("member_group_counts")
                or meta["studio_project_sha256"] != sha256_file(path)
            ):
                raise ValueError("Save both Studio projects again for this model.")
            project = json.loads(path.read_bytes())
            raw = (
                project["structure_groups"]
                if suffix == "Tcl.ospj"
                else {g["name"]: g["element_ids"] for g in project["groups"]}
            )
            selections.append(
                {name: sorted(raw.get(name, [])) for name in FAMILIES.values()}
            )
        if selections[0] != selections[1]:
            raise ValueError(
                "The two projects differ. Save both Studio projects again."
            )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        messagebox.showerror("Member groups", str(exc), parent=parent)
        return

    win = tk.Toplevel(parent)
    win.title(f"{case.root.name} · Studio member groups")
    body = ttk.Frame(win, padding=12)
    body.pack()
    ttk.Label(
        body, text="Select a group in either Studio and choose Only to isolate it."
    ).grid(row=0, columnspan=3, pady=6)
    feedback = tk.StringVar(
        win, value="Counts refer to elements, including mesh panels."
    )

    def copy(group, tags):
        win.clipboard_clear()
        win.clipboard_append(", ".join(map(str, tags)))
        feedback.set(f"Copied {len(tags):,} element tags for {group}.")

    for i, (name, tags) in enumerate(selections[0].items(), 1):
        ttk.Label(body, text=name[3:]).grid(row=i, column=0, sticky="w")
        ttk.Label(body, text=f"{len(tags):,}").grid(
            row=i, column=1, sticky="e", padx=10
        )
        ttk.Button(
            body,
            text="Copy element tags",
            command=lambda n=name[3:], t=tags: copy(n, t),
            state="normal" if tags else "disabled",
        ).grid(row=i, column=2, pady=2)
    ttk.Label(body, textvariable=feedback).grid(row=8, columnspan=3, pady=8)
    for col, (label, edition) in enumerate(
        (("Studio · Py", "openseespy"), ("Studio · Tcl", "tcl"))
    ):
        ttk.Button(body, text=label, command=lambda e=edition: open_project(e)).grid(
            row=9, column=2 * col
        )
