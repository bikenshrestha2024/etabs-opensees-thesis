"""Disjoint Studio member selections for the retained R90 layouts.
[REF docs/source/components/ui/studio_member_groups.py.md]
"""

import re
from collections import Counter

from components.model.common_sections import FRAMES
from components.nonlinear_time_history.wall_steel_plates import GROUP as PLATE, PART

FAMILIES = {
    "BEAM": "01 Beams",
    "COLUMN": "02 Columns",
    "BRACE": "03 Braces",
    "FVD": "04 FVD",
    "SHEAR WALL": "05 Shear walls",
    "COUPLING BEAM": "06 Coupling beams",
    "FLOOR": "07 Slabs",
}


# Keep the old labels readable in projects already open in a linked Studio.
SIZED = {
    "BEAM": "01 Beams · 480 × 1000 mm",
    "COLUMN": "02 Columns · 1100 × 1100 mm",
    "LARGE_COLUMN": "03 Columns · 1250 × 1250 mm",
    "BRACE": "04 Braces · SHS 350 × 350 × 16 · ribs 90 × 14 mm",
    "FVD": "05 FVD · Cd 5200 · α 0.4",
    "SHEAR WALL": "06 Shear walls · 600 mm",
    "COUPLING BEAM": "07 Coupling beams · 600 × 1500 mm",
    "FLOOR": "08 Slabs · 140 mm",
}


LINKS = "Coupling beam links"
PLATES = "09 Steel plates in the walls"      # only in models that have them
BRACES = "04 Braces · "                      # the rest of this name is the brace section of the model
BEAMS = "01 Beams · "                        # the rest of this name is the beam size of the model
ARCHIVE_BEAMS = {(480, 1000), (550, 1000)}   # mm, beams of earlier studies whose saved projects still open
CURRENT_COLUMN = "02 Columns · 1300 × 1300 mm"


def beam_group(width, depth):
    """Name of the beam group. Only the current size and the archived 480 and 550 mm beams are known.

    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    current = {tuple(float(v) for v in name.split()[1].split("*")) for name in FRAMES["BEAM"]}
    if (width, depth) not in current | ARCHIVE_BEAMS:
        raise ValueError(f"Unexpected BEAM dimensions {width, depth}")
    return f"{BEAMS}{width:g} × {depth:g} mm"


def brace_group(section):
    """Name of the brace group for a section name such as 350*350*16 SHS ribs 84*15 or 457.2*19.05 CHS.

    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    found = re.match(r"([\d.]+)\*(?:([\d.]+)\*)?([\d.]+) (SHS|CHS)(?: ribs ([\d.]+)\*([\d.]+))?$", str(section))
    if not found:
        return SIZED["BRACE"]
    size = " × ".join(v for v in found.group(1, 2, 3) if v)
    ribs = " · ribs {} × {} mm".format(*found.group(5, 6)) if found.group(5) else " mm" if found.group(4) == "CHS" else ""
    return f"{BRACES}{found.group(4)} {size}{ribs}"


def _groups_for(groups):
    beams = next((g for g in groups if g.startswith(BEAMS)), None)
    names = FAMILIES
    if beams:
        names = {**SIZED, "BEAM": beams, "BRACE": next((g for g in groups if g.startswith(BRACES)), SIZED["BRACE"])}
    if CURRENT_COLUMN in groups:
        more = {g: g for g in groups if g.startswith(BEAMS) and g != beams}
        names = {"BEAM": beams, **more, "COLUMN": CURRENT_COLUMN,
                 **{k: v for k, v in names.items() if k not in ("BEAM", "COLUMN", "LARGE_COLUMN")}}
    return {**names, PLATE: PLATES} if PLATES in groups else names


def complete(evidence):
    """True when a saved Studio project has every size group. [REF docs/source/components/ui/studio_member_groups.py.md]"""
    saved = evidence.get("member_group_counts", {})
    fixed = set(SIZED.values()) - {SIZED["BRACE"], SIZED["BEAM"]}
    if CURRENT_COLUMN in saved:
        fixed = (fixed - {SIZED["COLUMN"], SIZED["LARGE_COLUMN"]}) | {CURRENT_COLUMN}
    return fixed <= set(saved) and all(any(g.startswith(start) for g in saved) for start in (BRACES, BEAMS))


def _size_group(role, section, brace=None, plate=0.):
    if role in ("COLUMN", "BEAM", "BRACE"):
        dims = section["b"], section["h"]
        if role == "BEAM":
            return beam_group(*dims)
        if role == "COLUMN" and dims == (1300, 1300):
            return CURRENT_COLUMN
        if role == "COLUMN" and dims == (1250, 1250):
            return SIZED["LARGE_COLUMN"]
        expected = {"COLUMN": (1100, 1100), "BRACE": (350, 350)}
        if role == "BRACE" and brace and brace.endswith(" CHS"):
            if section.get("name") != brace:
                raise ValueError("CHS group and brace section differ")
            diameter = float(brace.partition("*")[0])
            expected["BRACE"] = (diameter, diameter)
        if dims != expected[role]:
            raise ValueError(f"Unexpected R90 {role} dimensions {dims}")
    elif role == "COUPLING BEAM" and "t" not in section:
        if (section["b"], section["h"]) != (600, 1500):
            raise ValueError(f"Unexpected R90 {role} dimensions")
    elif role == "SHEAR WALL" and section["t"] + plate == 600:          # the concrete beside the steel plate
        return SIZED[role]
    elif role != "FVD" and section["t"] != (140 if role == "FLOOR" else 600):
        raise ValueError(f"Unexpected R90 {role} thickness")
    return SIZED[role]


def replay_wall_splits(project, evidence, plan):
    """Show the linear domain's actual shell tags without drawing fictitious connector members.

    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    by_tag = {n["tag"]: n for n in project["nodes"]}
    for key, xyz in plan["new_nodes"].items():
        tag = int(key)
        if tag in by_tag or len(xyz) != 3:
            raise ValueError(f"Invalid return node {tag}")
        node = dict(
            tag=tag,
            support=[False] * 6,
            **{k: v * 1000 for k, v in zip("xyz", xyz, strict=True)},
        )
        by_tag[tag] = node
        project["nodes"].append(node)

    splits = {s["parent"]: s for s in plan["splits"]}
    if len(splits) != len(plan["splits"]):
        raise ValueError("Duplicate wall split parent")
    elements, assignments = [], []
    for el, record in zip(
        project["elements"], evidence["element_assignments"], strict=True
    ):
        split = splits.pop(el["tag"], None)
        if split is None:
            elements.append(el)
            assignments.append(record)
            continue
        if (
            el["group"] != "SHEAR WALL"
            or el["nodes"] != split["parent_nodes"]
            or record["studio_element"] != el["tag"]
            or not split["children"]
        ):
            raise ValueError(f"Wall split does not match panel {el['tag']}")
        for tag, ids in split["children"]:
            if len(ids) != 4 or len(set(ids)) != 4 or not set(ids) <= by_tag.keys():
                raise ValueError(f"Invalid child panel {tag}")
            elements.append(dict(el, tag=tag, nodes=ids))
            assignments.append(dict(record, studio_element=tag, wall_parent=el["tag"]))
    if splits:
        raise ValueError("Unmatched linear wall split parents")
    shown = {tuple(s["parent_nodes"]): s["children"] for s in plan["splits"]}
    for i in reversed([i for i, el in enumerate(elements) if el["group"] == PLATE and tuple(el["nodes"]) in shown]):
        el, record = elements[i], assignments[i]                    # a plate lies on the same nodes as its wall panel
        own = [(el["tag"] + PART * k, ids) for k, (_, ids) in enumerate(shown[tuple(el["nodes"])])]
        elements[i:i + 1] = [dict(el, tag=tag, nodes=ids) for tag, ids in own]
        assignments[i:i + 1] = [dict(record, studio_element=tag, wall_parent=el["tag"]) for tag, _ in own]
    project["elements"] = elements
    evidence["element_assignments"] = assignments
    evidence["linear_wall_mesh"] = {
        "added_nodes": len(plan["new_nodes"]),
        "split_parents": len(plan["splits"]),
        "solver_only_connectors": dict(
            Counter(link["kind"] for link in plan["connectors"])
        ),
    }


def assign(project, evidence, headers, brace=None):
    """Partition final Studio tags after replacement of FVD hosts.

    Coupling beams come as beam elements, or as wall panels when the project was built with them. The rigid links at the
    beam ends get a group of their own, outside the size selectors. `brace` is the section name of the braces in the model.
    [REF docs/source/components/ui/studio_member_groups.py.md]
    """
    braces = brace_group(brace)
    found = Counter()
    seen = set()
    sections = {s["tag"]: s for s in project["sections"]}
    first = next((sections[el["sec"]] for el in project["elements"] if el["group"] == "BEAM"), None)
    plated = {tuple(el.get("nodes", ())): sections[el["sec"]]["t"] for el in project["elements"] if el["group"] == PLATE}     # a plate lies on the nodes of its panel
    own = dict(BRACE=braces, BEAM=beam_group(first["b"], first["h"]) if first else SIZED["BEAM"])
    groups = {own.get(role, name): [] for role, name in SIZED.items()}
    columns = {(sections[e["sec"]]["b"], sections[e["sec"]]["h"]) for e in project["elements"] if e["group"] == "COLUMN"}
    if columns == {(1300, 1300)}:
        groups.pop(SIZED["COLUMN"])
        groups.pop(SIZED["LARGE_COLUMN"])
        groups[CURRENT_COLUMN] = []
        for e in project["elements"]:
            if e["group"] == "BEAM":
                section = sections[e["sec"]]
                groups.setdefault(beam_group(section["b"], section["h"]), [])
    header, links, plates = None, [], []
    for el, a in zip(project["elements"], evidence["element_assignments"], strict=True):
        tag = el["tag"]
        role = el["group"]
        if tag in seen or tag != a["studio_element"] or role not in (*FAMILIES, "COUPLING BEAM LINK", PLATE):
            raise ValueError("Invalid Studio element identity or role")
        seen.add(tag)
        plate = plated.get(tuple(el.get("nodes", ())), 0.)
        if role == "COUPLING BEAM LINK":
            a["selection_group"] = LINKS
            links.append(tag)
            continue
        if role == PLATE:
            a["selection_group"] = PLATES
            sections[el["sec"]]["name"] = f"Steel plates in the walls · {sections[el['sec']]['t']:g} mm"
            plates.append(tag)
            continue
        if role == "SHEAR WALL":
            if el["kind"] != "shell":
                raise ValueError("Expected shell panels for the core")
            source = str(a["source_object"])
            concrete = sections[el["sec"]]["t"]
            sections[el["sec"]]["name"] = "Shear walls · 600 mm" + (f", {concrete:g} mm of it concrete" if plate and concrete + plate == 600 else "")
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
        elif role == "COUPLING BEAM":
            found[str(a["source_object"])] += 1
            sections[el["sec"]]["name"] = "Coupling beams · 600 × 1500 mm"
        elif role == "FLOOR":
            sections[el["sec"]]["name"] = "Slabs · 140 mm"
        elif role == "FVD":
            if el["kind"] != "damper":
                raise ValueError("Expected a device at every FVD tag")
        # A damper's section points at the replaced host. Use the device role first.
        name = _size_group(role, sections[el["sec"]], brace, plate)
        name = braces if role == "BRACE" else name
        if name not in groups:
            raise ValueError(f"One BEAM size per model. Found {own['BEAM']} and {name}")
        a["selection_group"] = name
        groups[name].append(tag)
    if not headers or set(found) != set(headers):
        raise ValueError("Missing coupling beam objects")
    local = project.get("structure_groups", {})
    if any(
        n in groups or not set(tags).issubset(groups[SIZED["FVD"]])
        for n, tags in local.items()
    ):
        raise ValueError("Unexpected FVD location membership")
    # Keep local pairs, but put the size selectors first.
    if plates:
        groups[PLATES] = plates
    project["structure_groups"] = {**{k: v for k, v in groups.items() if v}, **({LINKS: links} if links else {}), **local}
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
    names = _groups_for(groups)
    if not groups.get(names["BEAM"]):
        return
    row = QHBoxLayout()
    selector = QComboBox()
    selector.setObjectName("ThesisMemberGroup")
    selector.setSizeAdjustPolicy(
        QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
    )
    selector.setMinimumContentsLength(15)
    selector.currentTextChanged.connect(selector.setToolTip)
    for name in _groups_for(groups).values():
        count = len(groups.get(name, ()))
        selector.addItem(f"{name[3:]} ({count:,})", name)
        if not count:
            selector.model().item(selector.count() - 1).setEnabled(False)
    selector.setToolTip(selector.currentText())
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
    layout.addWidget(QLabel("Member groups · element counts by size"))
    layout.addLayout(row)
    if names["BEAM"] == SIZED["BEAM"]:
        hint = QLabel(
            "100 coupling beams · two beam halves each. Solver scripts include joints and transfers."
            if getattr(window, "_beam_review", False)
            else "100 coupling beams · 2 shells each. Edge connectors are solver-only."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)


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
    for name in _groups_for(groups).values():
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
        from components.ui.studio_line_beams import beam_project

        selections = []
        line = beam_project(case, "tcl")
        for suffix in ("Tcl.ospj", "OpenSeesPy.osmodel"):
            path = (
                beam_project(case, "tcl" if suffix == "Tcl.ospj" else "openseespy")
                if line
                else max(folder.glob(prefix + "*_" + suffix), default=None)
            )
            if path is None:
                raise ValueError("Save both Studio projects first.")
            meta = json.loads(path.with_suffix(".materials.json").read_bytes())
            if (
                meta["model_sha256"] != case.model_sha256
                or not complete(meta)
                or meta.get("linked_config_sha256") != case.config_sha256
                or meta["studio_project_sha256"] != sha256_file(path)
            ):
                raise ValueError("Save both Studio projects again for this model.")
            project = json.loads(path.read_bytes())
            raw = (
                project["structure_groups"]
                if suffix == "Tcl.ospj"
                else {g["name"]: g["element_ids"] for g in project["groups"]}
            )
            if any(
                len(raw.get(name, [])) != count
                for name, count in meta["member_group_counts"].items()
            ):
                raise ValueError("The saved size counts differ from the project.")
            selections.append(
                {name: sorted(raw.get(name, [])) for name in meta["member_group_counts"]}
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
        win,
        value="100 coupling beams · 2 beam halves each."
        if line
        else "100 coupling beams · 2 shell panels per beam. Counts are elements.",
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
    ttk.Label(body, textvariable=feedback).grid(
        row=len(selections[0]) + 1, columnspan=3, pady=8
    )
    for col, (label, edition) in enumerate(
        (("Studio · Py", "openseespy"), ("Studio · Tcl", "tcl"))
    ):
        ttk.Button(body, text=label, command=lambda e=edition: open_project(e)).grid(
            row=len(selections[0]) + 2, column=2 * col
        )
