"""Source-bound ETABS Cartesian grid overlays in global metre coordinates.

[REF docs/source/components/ui/etabs_grid_display.py.md]
"""

import json
from math import cos, isfinite, radians, sin
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json


ACTION = "ETABS_GRID_PLAN"
LABEL = "ETABS grid plan"
ORIGIN_LABEL = "Global (0, 0, 0)"
TCL_SETTINGS_KEY = "thesis_etabs_grid_display"
_BUBBLES = {"a": "Start", "b": "End", "start": "Start", "end": "End", "both": "Both"}


def _sidecar(case):
    return require_unlinked_export_path(case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
                                       / case.model_sha256 / "ETABS_Display_Grid.json")


def _number(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("ETABS grid coordinates must be finite numbers.")
    return float(value)


def _lines(count, ids, ordinates, visible, bubbles):
    if not count or any(len(values) != count for values in (ids, ordinates, visible, bubbles)):
        raise ValueError("An ETABS grid axis has missing or incomplete line definitions.")
    result = []
    for label, ordinate, shown, bubble in zip(ids, ordinates, visible, bubbles, strict=True):
        if not label or type(shown) is not bool or str(bubble).casefold() not in _BUBBLES:
            raise ValueError(f"Invalid ETABS grid line {label!r}.")
        result.append(dict(id=label, ordinate=_number(ordinate), visible=shown,
                           bubble_loc=_BUBBLES[str(bubble).casefold()]))
    return result


def link_native_grid(case, path):
    """Bind a private ETABS capture. [REF docs/source/components/ui/etabs_grid_display.py.md]"""
    raw = json.loads(require_unlinked_export_path(Path(path)).read_bytes())
    if not case.source_edb_sha256 or raw["source_edb_sha256"] != case.source_edb_sha256 or raw["units"] != "m":
        raise ValueError("The grid capture must match the selected ETABS source and use metres.")
    grids = []
    for name, entry in raw["grids"].items():
        x, y, rz, kind, nx, ny, ids_x, ids_y, xs, ys, shown_x, shown_y, ends_x, ends_y, rc = entry["grid"]
        if (rc != 0 or kind != "Cartesian" or not name or
                entry["cartesian"][-1] != 0 or entry["cartesian"][18] != 0):
            raise ValueError(f"Grid {name!r} must have verified Cartesian axes without skew lines.")
        grids.append(dict(name=name, origin_m=[_number(x), _number(y), 0.], rotation_deg=_number(rz),
                          x=_lines(nx, ids_x, xs, shown_x, ends_x),
                          y=_lines(ny, ids_y, ys, shown_y, ends_y)))
    if not grids:
        raise ValueError("The ETABS source has no Cartesian grid systems.")
    destination = _sidecar(case)
    atomic_json(destination, dict(source_edb_sha256=case.source_edb_sha256,
                                  model_sha256=case.model_sha256, grids=grids))
    return destination


def load_grid(case):
    """Read this model's optional grid. [REF docs/source/components/ui/etabs_grid_display.py.md]"""
    path = _sidecar(case)
    if not path.is_file():
        return None
    overlay = json.loads(path.read_bytes())
    if not case.source_edb_sha256 or (overlay["source_edb_sha256"], overlay["model_sha256"]) != (
            case.source_edb_sha256, case.model_sha256):
        raise ValueError("The ETABS display grid belongs to a different source or model.")
    return overlay


def portable_grid_systems(overlay):
    """Build ogunc grid records. [REF docs/source/components/ui/etabs_grid_display.py.md]"""
    return [dict(name="Global")] + [
        dict(name=grid["name"] if grid["name"] != "Global" else "ETABS Global grid",
             coord=dict(origin=grid["origin_m"], rotation_deg=[0., 0., grid["rotation_deg"]]),
             grid=dict(x_grid_lines=grid["x"], y_grid_lines=grid["y"]))
        for grid in overlay["grids"]
    ]


def _span(values):
    if not values:
        return -1., 1.
    low, high = min(values), max(values)
    return (low - 1., high + 1.) if low == high else (low, high)


def plan_segments(overlay):
    """Yield world lines and label positions. [REF docs/source/components/ui/etabs_grid_display.py.md]"""
    for grid in overlay["grids"]:
        x0, y0, z0 = grid["origin_m"]
        angle = radians(grid["rotation_deg"])
        c, s = cos(angle), sin(angle)

        def world(x, y):
            return x0 + c*x - s*y, y0 + s*x + c*y, z0

        xs, ys = ([line["ordinate"] for line in grid[axis] if line["visible"]] for axis in ("x", "y"))
        bounds = (_span(ys), _span(xs))
        for index, axis in enumerate(("x", "y")):
            for line in grid[axis]:
                if not line["visible"]:
                    continue
                at = line["ordinate"]
                start, end = [world(at, t) if axis == "x" else world(t, at) for t in bounds[index]]
                bubbles = {"Start": (start,), "End": (end,), "Both": (start, end)}
                yield line["id"], start, end, bubbles[line["bubble_loc"]]


def open_grid_plan(parent, case):
    """Open the converter's grid plan. [REF docs/source/components/ui/etabs_grid_display.py.md]"""
    import tkinter as tk
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
    from matplotlib.figure import Figure

    overlay = load_grid(case)
    if overlay is None:
        raise ValueError("Link a native ETABS grid capture for this export first.")
    window = tk.Toplevel(parent)
    window.title(LABEL)
    figure = Figure(figsize=(8, 6), layout="constrained")
    axes = figure.add_subplot()
    for label, start, end, bubbles in plan_segments(overlay):
        axes.plot((start[0], end[0]), (start[1], end[1]), color="#546b82", linewidth=.8)
        for point in bubbles:
            axes.annotate(label, point[:2], color="#1b3956", ha="center", va="center",
                          bbox=dict(boxstyle="circle,pad=.18", fc="white", ec="#546b82"))
    base = [(x, y) for x, y, z in case.payload["nodes"].values() if abs(z) < 1e-7]
    if base:
        axes.scatter(*zip(*base), color="#546b82", s=9, zorder=3, label="OpenSees base nodes")
        axes.legend(loc="upper right", frameon=False)
    axes.scatter(0, 0, color="#b63d2b", zorder=4)
    axes.annotate(ORIGIN_LABEL, (0, 0), (8, 8), textcoords="offset points", color="#8f2d20")
    axes.set(xlabel="Global X (m)", ylabel="Global Y (m)", aspect="equal")
    axes.margins(.10)
    canvas = FigureCanvasTkAgg(figure, master=window)
    canvas.get_tk_widget().pack(fill="both", expand=True)
    NavigationToolbar2Tk(canvas, window)
    canvas.draw()
    return window


def install_tcl_grid(viewport):
    """Draw the linked Tcl grid. [REF docs/source/components/ui/etabs_grid_display.py.md]"""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPen

    default_grid = viewport._draw_grid

    def draw(painter, width, height):
        overlay = viewport.project.settings.get(TCL_SETTINGS_KEY)
        if overlay is None:
            return default_grid(painter, width, height)

        def project(point):
            pixels = viewport.camera.project(tuple(1000.*value for value in point), width, height)
            return QPointF(*pixels[:2]) if pixels is not None else None

        painter.save()
        try:
            painter.setFont(QFont("Segoe UI", 9))
            gray = QColor("#526b83")
            for label, start, end, bubbles in plan_segments(overlay):
                a, b = project(start), project(end)
                painter.setPen(QPen(gray, 1.0, Qt.PenStyle.DashLine))
                if a is not None and b is not None:
                    painter.drawLine(a, b)
                painter.setPen(QPen(gray, 1.0))
                for point in bubbles:
                    center = project(point)
                    if center is not None:
                        box = QRectF(center.x() - 10, center.y() - 10, 20, 20)
                        painter.setBrush(QColor("#f8fafc"))
                        painter.drawEllipse(box)
                        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, label)
            origin = project((0., 0., 0.))
            if origin is not None:
                painter.setPen(QPen(QColor("#9b3629"), 1.4))
                painter.setBrush(QColor("#f8fafc"))
                painter.drawEllipse(origin, 4., 4.)
                painter.drawText(origin + QPointF(8., -8.), ORIGIN_LABEL)
        finally:
            painter.restore()

    viewport._draw_grid = draw


def install_portable_origin(renderer, case):
    """Label ogunc's world origin. [REF docs/source/components/ui/etabs_grid_display.py.md]"""
    if load_grid(case) is None:
        return
    build_triad = renderer._build_origin_triad

    def draw(project):
        build_triad(project)
        if case.model_sha256 in project.meta.description:
            actor = renderer._plotter.add_point_labels([(0., 0., 0.)], [ORIGIN_LABEL],
                                                       name="thesis_global_origin", always_visible=True,
                                                       pickable=False, point_size=7, font_size=12)
            renderer._triad_actors.append(actor)

    renderer._build_origin_triad = draw
