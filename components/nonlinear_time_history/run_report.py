"""Excel workbook with a dashboard and Word report of one nonlinear time-history run.

    python -m components.nonlinear_time_history.run_report RUN_FOLDER

[REF docs/source/components/nonlinear_time_history/run_report.py.md]

The workbook has a dashboard with live formulas and native charts, one sheet per kind of member with all force actions,
the material states and the histories of the critical members. The Word report explains the model and shows the figures and
the tables of the highest values. A stopped or running run gives the same files, with the missing parts named.
Nothing here is a design approval.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import re
import sys

import numpy as np

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history import material_states, member_states, report_figures, report_tables, result_book
from components.nonlinear_time_history.result_book import AXES, COLOURS, INK, MUTED, SCOPE
from components.sections import concrete_grade
from components.validation import report_folder, report_sources

FOLDER = "RUN_REPORT"
WORKBOOK, REPORT, CARD = "Run_Report.xlsx", "Run_Report.docx", "Run_Report.json"
FONT = "Arial"
HEAD, BAND, WARN, GOOD = "#182941", "#F2F5F9", "#FBE3E3", "#E3F4E6"
FIRST = report_tables.HEADER_ROW + 1        # first data row of every table sheet
PLAIN, THOUSANDS = "General;-General", "#,##0,"      # axis formats: plain "General" takes the format of the cells, and the last comma divides by 1000
YIELDED = list(material_states.EVENTS)[list(material_states.EVENTS).index("STEEL_YIELDED"):]
SETTINGS = (
    ("event", "Ground motion"), ("orientation", "Record directions"), ("limit_state", "Limit state"), ("level", "Model level"), ("duration_s", "Length asked for (s, 0 is the full record)"),
    ("start_s", "Second of the record at which the run begins"),
    ("dt_s", "Time step (s)"), ("tolerance", "Convergence tolerance"), ("damping_percent", "Inherent damping (%)"), ("reinforcement", "Reinforcement"), ("beam_core", "Beam core"),
    ("column_core", "Column core"), ("wall_boundaries", "Confined wall ends"), ("coupling_beams", "Coupling beams"), ("hinge_stiffness", "Coupling-beam hinge stiffness factor"),
    ("hinge_pinching", "Coupling-beam hinge pinching"),
    ("beam_axial", "Beam axial stiffness share at the soft point"), ("braces", "Braces"), ("cd_factor", "Damper size factor"), ("method", "Solver method"))


def _name(text):
    return "'" + text + "'"


def _scale(path, width):
    """Scale that shows a picture ``width`` screen points wide, and its height at that scale."""
    from PIL import Image

    with Image.open(path) as image:
        across, down = image.size
        dots = float(image.info.get("dpi", (96, 96))[0])
    return width / (across * 96 / dots), width * down / across


def _best(table, key, pick=max):
    rows = [r for r in table.rows if r.get(key) is not None] if table else []
    return pick(rows, key=lambda r: r[key]) if rows else None


# --- workbook ---------------------------------------------------------------------------------------------------------------

class _Book:
    """Write the tables, then a dashboard that reads them with formulas."""

    def __init__(self, path, run, figures):
        import xlsxwriter

        self.book = xlsxwriter.Workbook(str(path), dict(nan_inf_to_errors=False))
        self.book.set_calc_mode("auto")
        self.run, self.tables, self.figures, self.formats = run, run["tables"], figures, {}
        self.dashboard = self.book.add_worksheet("Dashboard")
        self._settings()
        for table in self.tables.values():
            self._table(table)
        self._figures()
        self._literature()
        self._dashboard()
        self.book.close()

    def style(self, **options):
        key = tuple(sorted(options.items()))
        if key not in self.formats:
            self.formats[key] = self.book.add_format(dict(font_name=FONT, font_size=10, font_color=INK, valign="vcenter") | options)
        return self.formats[key]

    def _title(self, sheet, title, note="", wide=12):
        sheet.hide_gridlines(2)
        sheet.write(0, 0, title, self.style(bold=True, font_size=14, font_color=HEAD))
        sheet.write(1, 0, note, self.style(font_size=9, font_color=MUTED))
        sheet.set_row(0, 24)

    def _header(self, sheet, row, names):
        for k, name in enumerate(names):
            sheet.write(row, k, name, self.style(bold=True, font_color="#FFFFFF", bg_color=HEAD, text_wrap=True, font_size=9))
        sheet.set_row(row, 44)

    def _table(self, table):
        from xlsxwriter.utility import xl_rowcol_to_cell

        sheet = self.book.add_worksheet(table.name)
        self._title(sheet, table.title, table.note)
        self._header(sheet, report_tables.HEADER_ROW - 1, [c.header for c in table.columns])
        place = {c.key: k for k, c in enumerate(table.columns)}
        for n, row in enumerate(table.rows):
            line = FIRST - 1 + n
            for k, column in enumerate(table.columns):
                value, style = row.get(column.key), row["style"] if column.style == "row" else column.style
                look = self.style(num_format=style, **({} if n % 2 else dict(bg_color=BAND)))
                formula = column.formula
                if formula == "row":
                    formula = None if row["fixed"] or row["value"] is None else f'IF({{value}}<={{limit}},"{row["good"]}","{row["bad"]}")'
                used = re.findall(r"{(\w+)}", formula or "")
                if value is None:
                    sheet.write_blank(line, k, None, look)
                elif formula and (formula.startswith("MAX(") or all(isinstance(row.get(u), (int, float)) for u in used)):
                    sheet.write_formula(line, k, "=" + formula.format(**{u: xl_rowcol_to_cell(line, place[u]) for u in used}), look, value)
                elif isinstance(value, str) and value.startswith("https://"):
                    sheet.write_url(line, k, value, self.style(font_color="#1B64BE", underline=1), "Open")
                elif isinstance(value, str):
                    sheet.write_string(line, k, value, look)
                else:
                    sheet.write_number(line, k, value, look)
        last = FIRST - 2 + len(table.rows)
        for k, column in enumerate(table.columns):
            longest = max((len(str(r.get(column.key) or "").split("://")[0]) for r in table.rows[:200]), default=0) if column.style == "@" else 9
            sheet.set_column(k, k, min(60, max(10, longest + 2, len(column.header) / 2.6)))
            if column.formula and "/" in column.formula:
                sheet.conditional_format(FIRST - 1, k, last, k, dict(type="cell", criteria=">", value=1.0005, format=self.book.add_format(dict(bg_color=WARN, font_color="#9C1C1C", bold=True))))
            if column.formula and column.formula.startswith(("row", "IF(")):
                for text, colour in (("OK", GOOD), ("Met", GOOD), ("ABOVE LIMIT", WARN), ("DIFFERENT", WARN), ("PART OF THE RECORD", WARN)):
                    sheet.conditional_format(FIRST - 1, k, last, k, dict(type="cell", criteria="==", value=f'"{text}"', format=self.book.add_format(dict(bg_color=colour, bold=True))))
        if table.rows:
            sheet.autofilter(FIRST - 2, 0, last, len(table.columns) - 1)
        sheet.freeze_panes(FIRST - 1, min(2, len(table.columns) - 1))
        sheet.set_landscape()
        sheet.fit_to_pages(1, 0)
        sheet.repeat_rows(FIRST - 2)

    def cells(self, name, key):
        """Absolute address of one table column, with its sheet name."""
        from xlsxwriter.utility import xl_col_to_name

        table = self.tables[name]
        column = xl_col_to_name(next(k for k, c in enumerate(table.columns) if c.key == key))
        return f"{_name(name)}!${column}${FIRST}:${column}${FIRST - 1 + len(table.rows)}"

    def _settings(self):
        sheet = self.book.add_worksheet("Settings and model")
        self._title(sheet, "Settings of the run and nonlinear members of the model", "Values from Inputs.json and from the check of the assembled model.")
        self._header(sheet, 3, ("Setting", "Value"))
        line = 4
        for key, label in SETTINGS:
            if key in self.run["plan"]:
                value = self.run["plan"][key]
                sheet.write(line, 0, label, self.style())
                sheet.write(line, 1, value if isinstance(value, (int, float)) and not isinstance(value, bool) else str(value).replace("_", " "), self.style(align="left"))
                line += 1
        rows = _inventory(self.run)
        if rows:
            line += 2
            self._header(sheet, line, ("Members", "Elements", "Nonlinear", "Confined", "Element type", "How it is modelled"))
            for row in rows:
                line += 1
                for k, value in enumerate(row):
                    sheet.write(line, k, value, self.style(align="left"))
        sheet.set_column(0, 0, 46)
        sheet.set_column(1, 3, 20)
        sheet.set_column(4, 4, 26)
        sheet.set_column(5, 5, 90)

    def _figures(self):
        sheet = self.book.add_worksheet("Figures")
        self._title(sheet, "Figures", "The same figures are in the Word report and in the folder figures.")
        line = 3
        for name, title, path in self.figures:
            scale, height = _scale(path, 900)
            sheet.write(line, 0, title, self.style(bold=True))
            sheet.insert_image(line + 1, 0, str(path), dict(x_scale=scale, y_scale=scale, description=title, object_position=1))
            line += 3 + int(np.ceil(height / 20))

    def _literature(self):
        sheet = self.book.add_worksheet("Literature")
        self._title(sheet, "Sources: NBC 105:2025 clauses and literature", "The links open the clause in the code or the paper. Full source lists of all components are in the project folder LITERATURE.")
        plain, wrap, link = self.style(align="left"), self.style(text_wrap=True, align="left"), self.style(font_color="#1B64BE", underline=1)

        def block(line, heads, rows):
            self._header(sheet, line, heads)
            for line, (*values, url) in enumerate(rows, line + 1):
                for k, value in enumerate(values):
                    sheet.write(line, k, value, wrap if k in (0, 1, 3, 4, 5) else plain)
                sheet.write_url(line, len(values), url, link, url)
            return line

        line = block(3, ("Used for", "Clause of NBC 105:2025", "Printed page", "Title", "Table, figure or equation", "Link"),
                     [(c.use, c.label, c.page, c.title, c.item, c.link) for c in report_sources.CLAUSES])
        line = block(line + 3, ("Used for", "Authors", "Year", "Title", "Published in", "Part used", "Link"),
                     [(p.use, p.authors, int(p.year), p.title, p.published, p.where, p.link) for p in report_sources.PAPERS]) + 2
        for k, width in enumerate((46, 44, 13, 70, 52, 40, 60)):
            sheet.set_column(k, k, width)
        sheet.write(line, 0, "Limits of this run", self.style(bold=True))
        for k, text in enumerate(_limits(self.run), line + 1):
            sheet.write(k, 0, text, self.style())

    def _tiles(self):
        """(label, formula, stored value, number format, small text) of the headline numbers."""
        tiles, tables, run = [], self.tables, self.run
        limit = run["plan"]["limit_state"]
        for a in AXES:
            cells, peak = self.cells("Storeys", f"drift_{a}"), _best(tables["Storeys"], f"drift_{a}")
            tiles.append((f"Peak storey drift {a}", f"=MAX({cells})", peak[f"drift_{a}"], "0.00%", f"Storey {peak['storey']}. {limit} limit {peak['limit']:.1%}"))
        for a in AXES:
            cells, at = self.cells("Building history", f"shear_{a}"), int(np.argmax(abs(run["shear"][a])))
            tiles.append((f"Peak base shear {a}", f"=MAX(MAX({cells}),-MIN({cells}))/1000", float(abs(run["shear"][a][at])) / 1000, '#,##0.0 "MN"', f"At {run['time'][at]:.2f} s"))
        checks = {r["check"]: k for k, r in enumerate(tables["Checks"].rows)}
        value = lambda name, key: f"{_name('Checks')}!${'ABCDE'[[c.key for c in tables['Checks'].columns].index(key)]}${FIRST + checks[name]}"
        name = "Full record reached"
        record = tables["Checks"].rows[checks[name]]
        tiles.append(("Time reached", f"={value(name, 'value')}", record["value"], '0.00 "s"', f"of {record['limit']:g} s" if record["limit"] else "of the record"))
        name = "Largest energy balance error"
        if name in checks:
            tiles.append(("Energy balance error", f"={value(name, 'value')}", tables["Checks"].rows[checks[name]]["value"], "0.000%", "Share of the input energy"))
        if "Material state count" in tables:
            count = tables["Material state count"].rows
            for category in ("Beams", "Columns"):
                some = [r for r in count if r["category"] == category]
                if some:
                    where, total = self.cells("Material state count", "category"), sum(r["members"] for r in some)
                    top = "+".join(f'SUMIFS({self.cells("Material state count", e)},{where},"{category}")' for e in YIELDED)
                    tiles.append((f"{category} with yielded steel", f'=({top})/SUMIFS({self.cells("Material state count", "members")},{where},"{category}")',
                                  sum(r[e] for r in some for e in YIELDED) / total, "0.0%", f"of {total:,} elements"))
        ceiling = "gross RC reference" if report_tables._plated(run) else "shear limit"
        if "Wall piers" in tables and any(r["ratio"] for r in tables["Wall piers"].rows):
            tiles.append((f"Wall piers above the {ceiling}", f'=COUNTIF({self.cells("Wall piers", "ratio")},">1")', sum((r["ratio"] or 0) > 1 for r in tables["Wall piers"].rows), "0",
                          f"of {len(tables['Wall piers'].rows)} piers"))
        if "Wall planes" in tables:
            tiles.append((f"Whole walls above the {ceiling}", f'=COUNTIF({self.cells("Wall planes", "ratio")},">1")', sum(r["ratio"] > 1 for r in tables["Wall planes"].rows), "0",
                          f"of {len(tables['Wall planes'].rows)} walls"))
        if "Wall shear ACI" in tables:
            tiles.append(("Highest wall shear / ACI 318-25", f'=MAX({self.cells("Wall shear ACI", "use")})', max(r["use"] for r in tables["Wall shear ACI"].rows), "0.00", "the mean of the records decides"))
        if "Coupling beams" in tables:
            cells = self.cells("Coupling beams", "state")
            tiles.append(("Coupling beams yielded", f'=COUNTA({cells})-COUNTIF({cells},"Elastic")', sum(r["state"] != "Elastic" for r in tables["Coupling beams"].rows), "0",
                          f"of {len(tables['Coupling beams'].rows)} beams"))
        if "Braces" in tables and all(r["state"] for r in tables["Braces"].rows):
            cells = self.cells("Braces", "state")
            tiles.append(("Braces at buckling or yield", f'=COUNTA({cells})-COUNTIF({cells},"Below both strengths")', sum(r["state"] != "Below both strengths" for r in tables["Braces"].rows), "0",
                          f"of {len(tables['Braces'].rows)} braces"))
        if "Dampers" in tables:
            tiles.append(("Largest damper force", f'=MAX({self.cells("Dampers", "force_kN")})', _best(tables["Dampers"], "force_kN")["force_kN"], '#,##0 "kN"', f"{len(tables['Dampers'].rows)} dampers"))
        if "Beams" in tables:
            tiles.append(("Largest beam compression", f'=MAX({self.cells("Beams", "compression_kN")})', _best(tables["Beams"], "compression_kN")["compression_kN"], '#,##0 "kN"',
                          "Released beams" if run["plan"].get("beam_axial", 1.) < 1 else "Beams held by the rigid floor"))
        return tiles[:12]

    def _chart(self, title, x, y, series, reverse=False, **limits):
        chart = self.book.add_chart(dict(type="scatter", subtype="straight"))
        for (label, xs, ys), colour in zip(series, COLOURS):
            line = dict(color=INK, width=1.25, dash_type="dash") if label.endswith("limit") else dict(color=colour, width=1.75)
            chart.add_series(dict(name=label, categories="=" + xs, values="=" + ys, line=line))
        font = dict(name=FONT, size=9, color=MUTED, bold=False)
        axis = lambda name: dict(name=name, name_font=font, num_font=font, major_gridlines=dict(visible=True, line=dict(color="#E3E3E3", width=.5)),
                                 line=dict(color="#BBBBBB"), label_position="low")
        chart.set_x_axis(axis(x) | limits.get("x_axis", {}))
        chart.set_y_axis(axis(y) | dict(num_format="#,##0") | limits.get("y_axis", {}))
        chart.set_title(dict(name=title, name_font=dict(name=FONT, size=11, color=INK, bold=True), overlay=False))
        chart.set_legend(dict(position="bottom", font=font) if len(series) > 1 else dict(none=True))
        chart.set_size(dict(width=560, height=330))
        chart.set_chartarea(dict(border=dict(color="#DDDDDD")))
        return chart

    def _charts(self):
        tables, cells, out = self.tables, self.cells, []
        storey, top = cells("Storeys", "storey"), dict(y_axis=dict(min=0, max=5 * int(np.ceil(self.run["storeys"] / 5))))
        out.append(self._chart("Peak storey drift", "Storey drift", "Storey", [
            *((f"Direction {a}", cells("Storeys", f"drift_{a}"), storey) for a in AXES),
            (f"{self.run['plan']['limit_state']} limit", cells("Storeys", "limit"), storey)], x_axis=dict(num_format="0.0%", min=0), **top))
        if any(c.key == "total_VX_kN" for c in tables["Storeys"].columns):
            out.append(self._chart("Peak storey shear", "Storey shear (kN)", "Storey", [(f"Direction {a}", cells("Storeys", f"total_V{a}_kN"), storey) for a in AXES],
                                   x_axis=dict(num_format="#,##0", min=0), **top))
        time = cells("Building history", "time_s")
        end = dict(x_axis=dict(num_format=PLAIN, min=0, max=float(np.ceil(self.run["time"][-1]))))
        out.append(self._chart("Roof displacement", "Time (s)", "Displacement (mm)", [(f"Direction {a}", time, cells("Building history", f"roof_{a}")) for a in AXES], **end))
        if "Energy" in tables:
            when = cells("Energy", "time_s")
            out.append(self._chart("Energy", "Time (s)", "Energy (kJ)", [(c.header.removesuffix(" (kJ)"), when, cells("Energy", c.key)) for c in tables["Energy"].columns[1:-1]
                                                                       if any(r[c.key] for r in tables["Energy"].rows)], **end))
        keys = {c.key: c for c in tables["Histories"].columns} if "Histories" in tables else {}
        for title, x, y, a, b, style in (
                ("Critical beam", "Chord rotation (rad)", "Moment (kN·m)", "beam_theta_y_I", "beam_MY_I", PLAIN),
                ("Critical column", "Chord rotation (rad)", "Moment (kN·m)", "column_theta_y_I", "column_MY_I", PLAIN),
                ("Critical wall pier", "In-plane moment (MN·m)", "Axial compression (MN)", "pier_M_kNm", "pier_N_kN", THOUSANDS),
                ("Critical coupling beam", "Mid-span slip (m)", "Shear (kN)", "coupling_slip_m", "coupling_V_kN", PLAIN),
                ("Brace with the largest force", "Extension (m)", "Axial force (kN)", "brace_extension", "brace_N", PLAIN),
                ("Damper with the largest force", "Displacement (m)", "Force (kN)", "damper_stroke", "damper_force", PLAIN)):
            if a in keys and b in keys:
                out.append(self._chart(title, x, y, [(title, cells("Histories", a), cells("Histories", b))], x_axis=dict(num_format=style), **(dict(y_axis=dict(num_format=style)) if style == THOUSANDS else {})))
        return out

    def _dashboard(self):
        sheet, run = self.dashboard, self.run
        self._title(sheet, f"{run['layout']} nonlinear time history".strip(), result_book._title(run) + ". " + SCOPE)
        sheet.set_column(0, 23, 9.3)
        for n, (label, formula, value, style, small) in enumerate(self._tiles()):
            line, column = 3 + 4 * (n // 6), 3 * (n % 6)
            edge = dict(bg_color=BAND, indent=1)
            sheet.merge_range(line, column, line, column + 2, label, self.style(font_size=9, font_color=MUTED, text_wrap=True, right=5, right_color="#FFFFFF", **edge))
            sheet.merge_range(line + 1, column, line + 1, column + 2, "", self.style(num_format=style, font_size=18, bold=True, align="left", right=5, right_color="#FFFFFF", **edge))
            sheet.write_formula(line + 1, column, formula, self.style(num_format=style, font_size=18, bold=True, align="left", right=5, right_color="#FFFFFF", **edge), value)
            sheet.merge_range(line + 2, column, line + 2, column + 2, small, self.style(font_size=8, font_color=MUTED, right=5, right_color="#FFFFFF", **edge))
            sheet.set_row(line, 26)
            sheet.set_row(line + 1, 28)
            sheet.set_row(line + 3, 8)
        line = 12
        if "Material state count" in self.tables:
            line = self._state_strip(sheet, line)
        charts = self._charts()
        for n, chart in enumerate(charts):
            sheet.insert_chart(line + 17 * (n // 2), 9 * (n % 2), chart, dict(x_offset=4, y_offset=4, object_position=2))
        picture = next((f for f in self.figures if f[0] == "30_Member_States"), None)
        if picture:
            line += 17 * -(-len(charts) // 2) + 1
            sheet.write(line, 0, picture[1], self.style(bold=True, font_size=11))
            scale, _ = _scale(picture[2], 1130)
            sheet.insert_image(line + 1, 0, str(picture[2]), dict(x_scale=scale, y_scale=scale, description=picture[1]))
        sheet.set_portrait()
        sheet.set_paper(8)          # A3
        sheet.set_margins(.4, .4, .4, .4)
        sheet.fit_to_pages(1, 1)
        sheet.activate()

    def _state_strip(self, sheet, line):
        """Small table and one bar per member kind: the share of the members in every material state."""
        count, states = self.tables["Material state count"], [material_states.ELASTIC, *material_states.EVENTS]
        present = [c for c in report_tables.CATEGORIES.values() if any(r["category"] == c for r in count.rows)]
        sheet.write(line, 0, "Share of the members by the furthest material state", self.style(bold=True, font_size=11))
        head = self.style(font_size=8, font_color=MUTED, text_wrap=True, bottom=1, bottom_color="#BBBBBB")
        sheet.write(line + 1, 0, "Members", head)
        for k, state in enumerate(states):
            sheet.merge_range(line + 1, 1 + 2 * k, line + 1, 2 + 2 * k, material_states.TEXT[state], head)
        sheet.set_row(line + 1, 26)
        where, total = self.cells("Material state count", "category"), self.cells("Material state count", "members")
        for n, category in enumerate(present, line + 2):
            some = [r for r in count.rows if r["category"] == category]
            sheet.write(n, 0, category, self.style(font_size=9))
            for k, state in enumerate(states):
                look = self.style(num_format="0.0%", font_size=9, align="left")
                sheet.merge_range(n, 1 + 2 * k, n, 2 + 2 * k, "", look)
                sheet.write_formula(n, 1 + 2 * k, f'=SUMIFS({self.cells("Material state count", state)},{where},$A{n + 1})/SUMIFS({total},{where},$A{n + 1})', look,
                                    sum(r[state] for r in some) / sum(r["members"] for r in some))
        chart, last = self.book.add_chart(dict(type="bar", subtype="percent_stacked")), line + 1 + len(present)
        for k, state in enumerate(states):
            chart.add_series(dict(name=material_states.TEXT[state], categories=["Dashboard", line + 2, 0, last, 0], values=["Dashboard", line + 2, 1 + 2 * k, last, 1 + 2 * k],
                                  fill=dict(color=report_figures.RAMP[state]), border=dict(color="#FFFFFF", width=1), gap=45))
        font = dict(name=FONT, size=9, color=MUTED)
        chart.set_x_axis(dict(num_font=font, num_format="0%", min=0, max=1, major_unit=.2, major_gridlines=dict(visible=True, line=dict(color="#E3E3E3", width=.5))))
        chart.set_y_axis(dict(num_font=font, reverse=True, line=dict(color="#BBBBBB")))
        chart.set_legend(dict(position="bottom", font=font))
        chart.set_title(dict(none=True))
        chart.set_size(dict(width=1140, height=230))
        chart.set_chartarea(dict(border=dict(color="#DDDDDD")))
        sheet.insert_chart(last + 2, 0, chart, dict(x_offset=4, y_offset=2, object_position=2))
        return last + 15


def _inventory(run):
    found = report_tables._json(run["data"] / member_states.INVENTORY)
    if not found:
        return []
    return [(r["category"].capitalize(), r["elements"], r["nonlinear"], "Not applicable" if r["confined"] is None else r["confined"], ", ".join(r["types"]), r["note"]) for r in found["members"]]


def _limits(run):
    """Plain statements a reader needs beside the numbers."""
    out = [SCOPE]
    if not run["complete"]:
        out.append(f"The run holds the first {run['time'][-1]:g} s only. Later shaking can give higher values.")
    if run["plan"]["level"] == "NONLINEAR_RC":
        out += ["Beams, columns, walls, coupling beams, braces and dampers are nonlinear. Floor slabs and rigid links are elastic.",
                "Wall ends are confined. The wall web between them is plain unconfined concrete."]
        out.append(f"Each beam has a soft axial point with {run['plan']['beam_axial']:g} of its axial stiffness, so a rigid floor does not squeeze it. This share is a numerical choice from a "
                   "sensitivity test. The papers give no number for it." if run["plan"].get("beam_axial", 1.) < 1 else
                   "The beams have no axial release. The rigid floor holds both beam ends, so beam compression and beam strength are too high in this run.")
        if run["plan"].get("beam_axial", 1.) < 1 and (run["braces"] or run["devices"]):
            out.append("The braces and dampers end on rigid floors. The outrigger chord force passes through the floor, so the beams there show no axial force. "
                       "Take it from the horizontal parts of the brace and damper forces.")
    else:
        out.append("The tower is elastic with cracked stiffness. Only the dampers are nonlinear.")
    out.append("One ground motion does not give the design response. NBC 105:2025 asks for a set of records.")
    turn = run["plan"]["orientation"]
    out.append(f"This is the {turn} direction only. It is accepted here as a project check, because each run is long. "
               f"NBC 105:2025 §9.3.2.3(c) asks for two analyses of each pair. The second is {turn[::-1]}, with the two components interchanged.")
    gone = report_tables.missing(run["tables"], run)
    if gone:
        out.append("Not saved by this run: " + ", ".join(n.lower() for n in gone) + ".")
    return out


# --- Word report ------------------------------------------------------------------------------------------------------------

def findings(run):
    """Main results as short sentences with their numbers. [REF docs/source/components/nonlinear_time_history/run_report.py.md]"""
    tables, out = run["tables"], []
    x, y = (_best(tables["Storeys"], f"drift_{a}") for a in AXES)
    out.append(f"The peak storey drift is {x['drift_X']:.2%} in direction X (storey {x['storey']}) and {y['drift_Y']:.2%} in direction Y (storey {y['storey']}). "
               f"The {run['plan']['limit_state']} limit is {x['limit']:.1%}.")
    shear = [float(abs(run["shear"][a]).max()) / 1000 for a in AXES]
    out.append(f"The peak base shear is {shear[0]:,.1f} MN in X and {shear[1]:,.1f} MN in Y.")
    left = {a: result_book.stiffness_left(c) for a, c in result_book.softening(run).items()} if run["forces"] is not None else {}
    if all(left.get(a) for a in AXES):
        out.append(f"At the largest roof displacement the building keeps {left['X']:.0%} of its early stiffness in X and {left['Y']:.0%} in Y (base moment divided by roof displacement).")
    order = sorted((r for r in tables["Yielding"].rows if r["yielded"]), key=lambda r: r["first_s"]) if "Yielding" in tables else []
    if order:
        out.append("Yielding starts " + ", then ".join(f"in the {r['members'].lower()} at {r['first_s']:.1f} s ({r['share']:.0%} by the end)" for r in order) + ".")
    if "Material state count" in tables:
        rows = tables["Material state count"].rows
        parts = []
        for category in report_tables.CATEGORIES.values():
            some = [r for r in rows if r["category"] == category]
            if some:
                total = sum(r["members"] for r in some)
                parts.append(f"{sum(r[e] for r in some for e in YIELDED) / total:.1%} of the {category.lower()}")
        crushed, yielded = sum(r["CORE_CRUSHED"] for r in rows), sum(r[e] for r in rows for e in YIELDED)
        out.append((f"Steel yielded in {', '.join(parts[:-1])}{' and ' if len(parts) > 1 else ''}{parts[-1]}. " if yielded else "No bar in a beam, column or wall yielded. ")
                   + (f"The confined core passed its strain limit in {crushed:,} elements." if crushed else "No confined core passed its strain limit."))
    if "Beams" in tables:
        worst = _best(tables["Beams"], "compression_kN")
        out.append(f"The largest beam axial compression is {worst['compression_kN']:,.0f} kN and the largest beam moment is {_best(tables['Beams'], 'MY_kNm')['MY_kNm']:,.0f} kN·m.")
    plated = report_tables._plated(run)
    ceiling = "hypothetical gross RC reference" if plated else "shear stress limit"
    if "Wall piers" in tables and any(r["ratio"] for r in tables["Wall piers"].rows):
        some = tables["Wall piers"].rows
        worst = _best(tables["Wall piers"], "ratio")
        above, few = sum((r["ratio"] or 0) > 1 for r in some), sum(r["screen"] == "More horizontal steel" for r in some)
        out.append(f"{above} of {len(some)} wall piers are above the {ceiling}. The highest ratio is {worst['ratio']:.2f} in pier {worst['pier']}."
                   + (" The comparison assigns all shear to concrete and bars. Composite shear transfer requires separate verification." if plated
                      else f" The horizontal bars are too few in {few} more." if few else ""))
    if "Wall planes" in tables:
        some, worst = tables["Wall planes"].rows, _best(tables["Wall planes"], "ratio")
        out.append(f"On the planes through the openings, {sum(r['ratio'] > 1 for r in some)} of {len(some)} whole walls are above the {ceiling} "
                   f"(NBC 105:2025 Annex A §5.6(1), p. 79). The highest ratio is {worst['ratio']:.2f} in wall {worst['plane']}.")
    if "Wall shear ACI" in tables:
        some = tables["Wall shear ACI"].rows
        tops = [max((r for r in some if r["scope"] == scope), key=lambda r: r["use"]) for scope in dict.fromkeys(r["scope"] for r in some)]
        out.append(("The project wall shear screen reaches " if plated else "Against ACI 318-25 Appendix A (§A.11.3.2.1, p. 630) the highest wall shear of this record is ") + " and ".join(
            f"{r['use']:.2f} of the allowed stress for {r['member'] if r['member'].startswith('All') else 'pier ' + r['member']} in storey {r['storey']}" for r in tops).replace("for All", "for all")
            + (". The plate reference requires evidence for boundaries, buckling restraint and force transfer." if plated else ". The rule judges the mean of the records."))
    if "Coupling beams" in tables:
        some = tables["Coupling beams"].rows
        worst = _best(tables["Coupling beams"], "rotation_mrad")
        out.append(f"{sum(r['state'] != 'Elastic' for r in some)} of {len(some)} coupling beams yielded in shear. The largest hinge rotation is {worst['rotation_mrad']:.1f} mrad. "
                   f"Strength loss starts from {min(r['plateau_mrad'] for r in some):.0f} mrad.")
    if "Braces" in tables:
        some = tables["Braces"].rows
        out.append(f"The largest brace compression is {_best(tables['Braces'], 'compression_kN')['compression_kN']:,.0f} kN." if not some[0]["state"] else
                   _brace_sentence(some))
    if "Dampers" in tables:
        worst, input_energy = _best(tables["Dampers"], "force_kN"), float(run["energy"]["input_kJ"][-1]) if run["energy"] else 0.
        taken = sum(r["energy_kJ"] for r in tables["Dampers"].rows)
        out.append(f"Peak damper force is {worst['force_kN']:,.0f} kN. The separate peak terminal travel is {_best(tables['Dampers'], 'stroke_mm')['stroke_mm']:.1f} mm."
                   + (f" Terminal work including spring storage is {taken / input_energy:.1%} of seismic input." if input_energy > 0 else ""))
    return out


def _brace_sentence(rows):
    """How many braces came near their strengths. The forces are counted, because the names of the states differ between brace types."""
    near = lambda key: sum((r[key] or 0.) >= report_tables.NEAR for r in rows)
    short = max((r["shorter_mm"] or 0. for r in rows), default=0.)
    return (f"{near('compression_ratio')} of {len(rows)} braces reached at least {report_tables.NEAR:.0%} of the buckling load and {near('tension_ratio')} at least "
            f"{report_tables.NEAR:.0%} of tension yield. The largest shortening is {short:.1f} mm. A buckled or yielded brace keeps working, so its change of length decides.")


class _Word:
    WIDTH = 17.0        # cm between the margins of an A4 page

    def __init__(self, run, figures):
        from docx import Document
        from docx.shared import Cm, Pt, RGBColor

        self.doc, self.run, self.tables = Document(), run, run["tables"]
        self.figures, self.numbers = {n: (t, p) for n, t, p in figures}, dict(Figure=0, Table=0)
        section = self.doc.sections[0]
        section.page_width, section.page_height = Cm(21.0), Cm(29.7)
        section.left_margin = section.right_margin = Cm(2)
        section.top_margin = section.bottom_margin = Cm(2)
        ink, dark, muted = (RGBColor.from_string(c.lstrip("#")) for c in (INK, HEAD, MUTED))
        for name, size, colour, bold, before, after in (("Normal", 10.5, ink, None, 0, 6), ("Title", 22, dark, True, 0, 4), ("Heading 1", 15, dark, True, 16, 6), ("Heading 2", 12, dark, True, 10, 4),
                                                        ("Caption", 9, muted, False, 2, 10), ("List Bullet", 10.5, ink, None, 0, 3)):
            style = self.doc.styles[name]
            style.font.name, style.font.size, style.font.color.rgb = FONT, Pt(size), colour
            fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
            for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
                fonts.attrib.pop(f"{{http://schemas.openxmlformats.org/wordprocessingml/2006/main}}{key}", None)
            if bold is not None:
                style.font.bold = bold
            style.paragraph_format.space_before, style.paragraph_format.space_after = Pt(before), Pt(after)
            style.paragraph_format.keep_with_next = name.startswith("Heading")
        self._footer(section)

    def _footer(self, section):
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        paragraph = section.footer.paragraphs[0]
        paragraph.style = self.doc.styles["Caption"]
        paragraph.add_run(f"{SCOPE}  Page ")
        for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
            run = paragraph.add_run()
            node = OxmlElement("w:fldChar" if kind else "w:instrText")
            node.set(qn("w:fldCharType"), kind) if kind else setattr(node, "text", text)
            run._r.append(node)

    def heading(self, text, level=1):
        self.doc.add_heading(text, level)

    def text(self, value, style=None):
        return self.doc.add_paragraph(value, style)

    def bullets(self, lines):
        for line in lines:
            self.doc.add_paragraph(line, "List Bullet")

    def _caption(self, kind, text, above=False):
        self.numbers[kind] += 1
        paragraph = self.doc.add_paragraph(f"{kind} {self.numbers[kind]}. {text}", "Caption")
        paragraph.paragraph_format.keep_with_next = above
        return self.numbers[kind]

    def figure(self, *names, note=""):
        from docx.shared import Cm

        for name in names:
            if name in self.figures:
                title, path = self.figures[name]
                self.doc.add_picture(str(path), width=Cm(self.WIDTH))
                holder = self.doc.paragraphs[-1]
                holder.paragraph_format.keep_with_next = True
                holder.paragraph_format.space_after = 0
                self.doc.inline_shapes[-1]._inline.docPr.set("descr", title)
                self._caption("Figure", title + "." + (f" {note}" if note else ""))

    def table(self, caption, headers, rows, widths=None, words=(0,)):
        """A plain table. The columns listed in ``words`` hold text, the others are right-aligned numbers."""
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt

        if not rows:
            return
        self._caption("Table", caption, above=True)
        table = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        table.autofit = False
        widths = widths or [1.] * len(headers)
        widths = [self.WIDTH * w / sum(widths) for w in widths]
        properties = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "bottom", "insideH"):
            line = OxmlElement(f"w:{side}")
            for key, value in (("val", "single"), ("sz", "4"), ("space", "0"), ("color", "C9CED6")):
                line.set(qn(f"w:{key}"), value)
            borders.append(line)
        properties.append(borders)
        margins = OxmlElement("w:tblCellMar")
        for side in ("left", "right"):
            space = OxmlElement(f"w:{side}")
            space.set(qn("w:w"), "60")
            space.set(qn("w:type"), "dxa")
            margins.append(space)
        properties.append(margins)
        for column, width in zip(table.columns, widths):
            column.width = Cm(width)
        for n, values in enumerate((headers, *rows)):
            row = table.rows[n]
            for flag in ("w:cantSplit", *(("w:tblHeader",) if n == 0 else ())):
                row._tr.get_or_add_trPr().append(OxmlElement(flag))
            for k, (cell, value) in enumerate(zip(row.cells, values)):
                cell.width = Cm(widths[k])
                paragraph = cell.paragraphs[0]
                paragraph.paragraph_format.space_after = paragraph.paragraph_format.space_before = Pt(1.5)
                paragraph.paragraph_format.keep_with_next = n < min(3, len(rows))
                if k not in words:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                run = paragraph.add_run("" if value is None else str(value))
                run.font.size, run.bold = Pt(8 if len(headers) > 8 else 8.5), n == 0
                if n == 0:
                    shade = OxmlElement("w:shd")
                    for key, colour in (("val", "clear"), ("color", "auto"), ("fill", BAND.lstrip("#"))):
                        shade.set(qn(f"w:{key}"), colour)
                    cell._tc.get_or_add_tcPr().append(shade)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)

    def top(self, name, caption, order, columns, count=10):
        """The ``count`` rows of a table with the highest ``order``. ``columns`` are (key, header, format, relative width)."""
        table = self.tables.get(name)
        if table is None:
            return
        rows = sorted((r for r in table.rows if r.get(order) is not None), key=lambda r: -r[order])[:count]
        columns = [c for c in columns if any(r.get(c[0]) not in (None, "") for r in rows)]
        write = lambda v, style: "" if v is None else v if isinstance(v, str) else format(v, style)
        self.table(caption, [c[1] for c in columns], [[write(r.get(c[0]), c[2]) for c in columns] for r in rows], [c[3] for c in columns],
                   [k for k, c in enumerate(columns) if not c[2]])

    def write(self, path):
        run, tables = self.run, self.tables
        nonlinear = run["plan"]["level"] == "NONLINEAR_RC"
        self.doc.add_paragraph(f"{run['layout']} nonlinear time history report".strip(), "Title")
        self.text(result_book._title(run) + ".")
        self.heading("Main results")
        self.bullets(findings(run))
        self.heading("Model and settings")
        self.table("Settings of the run", ("Setting", "Value"), [(label, str(run["plan"][k]).replace("_", " ")) for k, label in SETTINGS if k in run["plan"]], (3, 2), (0, 1))
        self.figure("44_Earthquake", note="The times in all other figures start at the first calculated second.")
        inventory = _inventory(run)
        self.table("Nonlinear members of the assembled model", ("Members", "Elements", "Nonlinear", "Confined", "How it is modelled"),
                   [(r[0], f"{r[1]:,}", f"{r[2]:,}", r[3] if isinstance(r[3], str) else f"{r[3]:,}", r[5]) for r in inventory], (1.6, 1.1, 1.2, 1.4, 4.6), (0, 4))
        if nonlinear:
            self.heading("Rigid floors and the axial release of the beams", 2)
            self.text("Rigid floor and rigid diaphragm are two names for the same thing. Every floor has one constraint that keeps the distances between its points in plan. "
                      "Rigid links are something else. They connect the coupling beams to the wall edges.")
            self.text("A concrete beam becomes longer when it cracks and when its bars yield [7, 8]. In a real building the floor gives way a little. A rigid floor in a model does not, so it presses the "
                      "beam back. The false compression raises the bending strength of the beam. Barbagallo et al. [1] described this error and removed it with a soft axial part in "
                      "each beam. The same idea is used in [2] to [5].")
            self.text("In this model the soft part is one extra integration point at the middle of the beam. It has a very low axial stiffness and a high stiffness in bending, shear and torsion."
                      if run["plan"].get("beam_axial", 1.) < 1 else "This run does not have the soft axial part. Its beam compression and beam strength are therefore too high.")
            self.figure("43_Beam_Fix")
        self.heading("Building response")
        self.figure("01_Storey_Drift", "02_Floor_Displacement", "03_Floor_Acceleration", "04_Storey_Shear", "05_Overturning_Moment", "06_Roof_History", "07_Base_Shear_Roof", "25_Softening", "17_Residual_Drift", "24_Floor_Spectra")
        shears = any(c.key == "total_VX_kN" for c in tables["Storeys"].columns)
        self.table("Peak storey response", ("Storey", "Drift X (%)", "Drift Y (%)", "Disp. X (mm)", "Disp. Y (mm)", "Acc. X (m/s²)", "Acc. Y (m/s²)", *(("Shear X (MN)", "Shear Y (MN)") if shears else ())),
                   [(r["storey"], f"{100 * r['drift_X']:.3f}", f"{100 * r['drift_Y']:.3f}", f"{r['disp_X']:.0f}", f"{r['disp_Y']:.0f}", f"{r['accel_X']:.2f}", f"{r['accel_Y']:.2f}",
                     *((f"{r['total_VX_kN'] / 1000:.1f}", f"{r['total_VY_kN'] / 1000:.1f}") if shears else ())) for r in reversed(tables["Storeys"].rows)])
        if "Beams" in tables:
            self.heading("Beams")
            self.figure("34_Beam_Peaks", "35_Beam_Actions", "20_Beam_Loop", "32_Beam_Materials")
            self.top("Beams", "Ten beam elements with the largest chord rotation", "rotation_mrad", (
                ("member", "Member", "", 1.1), ("storey", "Storey", "d", 1), ("compression_kN", "Compr. (kN)", ",.0f", 1), ("tension_kN", "Tension (kN)", ",.0f", 1.1), ("VZ_kN", "Shear (kN)", ",.0f", 1),
                ("MY_kNm", "Moment (kN·m)", ",.0f", 1.1), ("T_kNm", "Torsion (kN·m)", ",.0f", 1.1), ("rotation_mrad", "Rotation (mrad)", ".2f", 1.1), ("lengthening_mm", "Longer by (mm)", ".2f", 1), ("state", "State", "", 2.2)))
        if "Columns" in tables:
            self.heading("Columns")
            self.figure("36_Column_Peaks", "11_Column_Axial", "37_Column_Actions", "21_Column_Loop", "33_Column_Materials")
            self.top("Columns", "Ten columns with the largest axial compression", "compression_kN", (
                ("member", "Member", "", 1.1), ("storey", "Storey", "d", 1), ("compression_kN", "Compr. (kN)", ",.0f", 1.1), ("tension_kN", "Tension (kN)", ",.0f", 1.1), ("VY_kN", "Shear y (kN)", ",.0f", 1),
                ("VZ_kN", "Shear z (kN)", ",.0f", 1), ("MY_kNm", "Moment y (kN·m)", ",.0f", 1.1), ("MZ_kNm", "Moment z (kN·m)", ",.0f", 1.1), ("T_kNm", "Torsion (kN·m)", ",.0f", 1.1), ("state", "State", "", 1.9)))
        if "Wall piers" in tables:
            self.heading("Shear walls")
            self.figure("38_Pier_Peaks", "39_Pier_Actions", "23_Pier_Force_Path", "14_Pier_Shear", "22_Wall_Edge_Strain")
            ranked = "ratio" if any(r["ratio"] for r in tables["Wall piers"].rows) else "shear_kN"
            label = "Ten highest gross RC reference stresses" if report_tables._plated(self.run) else "Ten wall piers with the highest shear stress"
            self.top("Wall piers", label, ranked, (
                ("pier", "Pier", "", 2.3), ("storey", "Storey", "d", 1), ("compression_kN", "Compr. (kN)", ",.0f", 1.1), ("tension_kN", "Tension (kN)", ",.0f", 1.1), ("shear_kN", "Shear (kN)", ",.0f", 1),
                ("M_kNm", "Moment (kN·m)", ",.0f", 1.1), ("M_OUT_kNm", "Out-of-plane (kN·m)", ",.0f", 1.2), ("T_kNm", "Torsion (kN·m)", ",.0f", 1.1), ("ratio", "Stress / limit", ".2f", .9)))
        if "Steel plates" in tables:
            self.heading("Steel plates in the walls", 2)
            self.figure("45_Plate_Actions")
            self.top("Steel plates", "Ten steel plates with the largest share of their shear strength", "ratio", (
                ("pier", "Pier", "", 2.3), ("storey", "Storey", "d", .8), ("V_kN", "Shear (kN)", ",.0f", 1), ("ratio", "Shear / strength", ".2f", 1), ("compression_kN", "Compr. (kN)", ",.0f", 1),
                ("tension_kN", "Tension (kN)", ",.0f", 1), ("M_kNm", "Moment (kN·m)", ",.0f", 1.1), ("V_OUT_kN", "Out-of-plane shear (kN)", ",.0f", 1.1),
                ("M_OUT_kNm", "Out-of-plane moment (kN·m)", ",.1f", 1.2), ("T_kNm", "Torsion (kN·m)", ",.1f", 1), ("use", "Use, all forces", ".2f", .9)))
        if "Wall planes" in tables:
            self.top("Wall planes", "Ten whole walls with the highest shear stress through their openings", "ratio", (
                ("plane", "Wall", "", 2.3), ("storey", "Storey", "d", 1), ("piers", "Piers", "d", .8), ("area", "Net area (m²)", ".2f", 1), ("shear_kN", "Shear (kN)", ",.0f", 1),
                ("stress", "Stress (MPa)", ".2f", 1), ("ratio", "Stress / limit", ".2f", .9), ("time", "Time (s)", ".2f", .9)))
        if "Wall shear ACI" in tables:
            self.top("Wall shear ACI", "Ten highest wall shear stresses against ACI 318-25 Appendix A", "use", (
                ("scope", "Checked together", "", 1.8), ("member", "Wall or pier", "", 2.2), ("storey", "Storey", "d", .8), ("stress", "Stress (MPa)", ".2f", 1),
                ("limit", "Allowed (MPa)", ".2f", 1), ("use", "Stress / allowed", ".2f", 1), ("decides", "Strength set by", "", 1.1)))
        if "Coupling beams" in tables or "Openings" in tables:
            self.heading("Wall openings and coupling beams")
            self.figure("40_Coupling_Peaks", "41_Coupling_Actions", "13_Coupling_Beam_Loop", "12_Coupling_Beam_Rotation")
            self.top("Coupling beams", "Ten coupling beams with the largest hinge rotation", "rotation_mrad", (
                ("beam", "Beam", "", .8), ("bay", "Bay", "", .8), ("storey", "Storey", "d", 1), ("shear_kN", "Shear (kN)", ",.0f", 1), ("ratio", "Shear / capacity", ".2f", 1), ("end_moment_kNm", "End moment (kN·m)", ",.0f", 1.2),
                ("N_kN", "Axial (kN)", ",.0f", 1), ("T_kNm", "Torsion (kN·m)", ",.1f", 1.1), ("rotation_mrad", "Rotation (mrad)", ".2f", 1.1), ("state", "State", "", 1.3)))
            if "Openings" in tables:
                for r in tables["Openings"].rows:
                    r["worst"] = max((r.get(f"{s}_shear_kN") or 0. for s in ("left", "right")), default=0.)
                self.top("Openings", "Ten openings with the largest pier shear beside them", "worst", (
                    ("opening", "Opening", "", 2), ("storey", "Storey", "d", 1), ("left_shear_kN", "Left shear (kN)", ",.0f", 1), ("right_shear_kN", "Right shear (kN)", ",.0f", 1), ("left_M_kNm", "Left moment (kN·m)", ",.0f", 1.1),
                    ("right_M_kNm", "Right moment (kN·m)", ",.0f", 1.1), ("left_strain_compression", "Left jamb compr. (‰)", ".2f", 1.1), ("right_strain_compression", "Right jamb compr. (‰)", ".2f", 1.1), ("beam_state", "Beam", "", 1)))
        if "Braces" in tables:
            self.heading("Steel braces")
            self.figure("42_Brace")
            self.top("Braces", "Ten braces with the highest compression", "compression_ratio" if tables["Braces"].rows[0]["state"] else "compression_kN", (
                ("brace", "Brace", "", .8), ("storey", "Storey", "d", 1), ("tension_kN", "Tension (kN)", ",.0f", 1.1), ("tension_ratio", "Tension / yield", ".2f", 1), ("compression_kN", "Compr. (kN)", ",.0f", 1),
                ("compression_ratio", "Compr. / buckling", ".2f", 1.1), ("shorter_mm", "Shortening (mm)", ".1f", 1.1), ("state", "State", "", 2.2)))
        if "Dampers" in tables:
            self.heading("Fluid viscous dampers")
            self.figure("08_Damper_Loop", "09_Damper_Peaks")
            self.top("Dampers", "Ten dampers with the largest force", "force_kN", (
                ("frame", "Damper", "", 1), ("axis", "Direction", "", .9), ("storey", "Storey", "d", 1), ("Cd", "Cd (kN·(s/m)^α)", ",.0f", 1.4), ("alpha", "α", ".2f", .6), ("force_kN", "Force (kN)", ",.0f", 1),
                ("stroke_mm", "End travel (mm)", ".1f", 1.3), ("velocity_m_s", "End speed (m/s)", ".3f", 1.1), ("energy_kJ", "End work (kJ)", ",.0f", 1)))
        if "Concrete strengths" in tables:
            self.heading("Unconfined and confined strength")
            self.text(concrete_grade.BASIS_NOTE + " The cover and the wall webs are unconfined. The hoops confine the core of the beams and columns, the wall ends and the diagonals of the coupling beams. "
                      "The design checks for gravity, ESM and MRSM use the lower design stress. The nonlinear model uses the unconfined and confined strengths below. "
                      "The value for the coupling beam diagonals informs only, because their small cage lies outside the tests behind the formula. Their strength comes from the diagonal bars.")
            write = lambda r, low, high, style: "–" if r[low] is None else format(r[low], style) if abs(r[high] - r[low]) < .05 else f"{r[low]:{style}} to {r[high]:{style}}"
            self.table("Concrete of every member size", ("Members", "Size (mm)", "Hoops (mm)", "Design stress (MPa)", "Unconfined, cylinder (MPa)", "Confined, cylinder (MPa)", "Unconfined lost at (%)", "Hoops break at (%)"),
                       [(r["element"], r["size"], r["hoops"], f"{r['design_MPa']:.1f}", f"{r['cylinder_MPa']:.1f}", write(r, "fcc_low_MPa", "fcc_high_MPa", ".1f"), f"{r['lost_pct']:.2f}",
                         write(r, "ecu_low_pct", "ecu_high_pct", ".2f")) for r in tables["Concrete strengths"].rows], (1.6, 1.3, 1.5, 1, 1, 1.3, 1, 1.2), (0, 1, 2))
            if "Section strengths" in tables:
                self.table("Strength of the governing sections", ("Members", "Size (mm)", "Bending", "Axial, unconfined (kN)", "Axial, confined core (kN)", "At axial force (kN)", "Design moment (kN·m)",
                                                                  "Unconfined moment (kN·m)", "Confined moment (kN·m)", "Ductility"),
                           [(r["element"], r["size"], r["direction"], f"{r['plain_axial_kN']:,.0f}", f"{r['confined_axial_kN']:,.0f}", f"{r['axial_kN']:,.0f}", f"{r['design_kNm']:,.0f}",
                             f"{r['plain_kNm']:,.0f}", f"{r['confined_kNm']:,.0f}", " to ".join(f"{v:.1f}" for v in (r["plain_ductility"], r["confined_ductility"]) if v))
                            for r in tables["Section strengths"].rows], (1.1, 1.2, 1.1, 1.1, 1.1, 1, 1.1, 1.2, 1.1, 1.1), (0, 1, 2))
        if "Material state count" in tables:
            self.heading("Material states")
            self.text("Each beam and column end has three materials: the unconfined cover, the core confined by the hoops, and the bars. The run saves the strain of the section, and "
                      "the state of each material follows from its own strain limits. A wall element is judged at its two edges, by the plain concrete of the web or the confined concrete of the pier end.")
            self.figure("30_Member_States", "31_State_Timeline", "18_Yielded_Members", "19_Yield_Sequence")
            states, rows = [material_states.ELASTIC, *material_states.EVENTS], tables["Material state count"].rows
            self.table("Elements by the furthest material state", ("Members", "Elements", *(material_states.TEXT[s] for s in states)),
                       [(c, f"{sum(r['members'] for r in some):,}", *(f"{sum(r[s] for r in some):,}" for s in states)) for c in report_tables.CATEGORIES.values()
                        if (some := [r for r in rows if r["category"] == c])], (1.1, 1.1, 1.3, 1.1, 1.4, 1, 1.4, 1.2, 1.3))
        elif self.run["states"]:
            self.heading("Yielded members")
            self.text("This run did not save what is needed for the state of every material. Its peak strains show which members yielded.")
            self.figure("18_Yielded_Members", "19_Yield_Sequence")
        if "Yielding" in tables:
            self.table("Members past yield, and the building when the first one yields", ("Members", "Number", "Past yield", "First at (s)", "Half by (s)", "Roof X (mm)", "Shear X (MN)", "Roof Y (mm)", "Shear Y (MN)"),
                       [(r["members"], f"{r['total']:,}", f"{r['yielded']:,} ({r['share']:.0%})", *((f"{r['first_s']:.1f}", f"{r['half_s']:.1f}", *(v for a in AXES for v in (f"{r[f'roof_{a}_mm']:.0f}", f"{r[f'shear_{a}_MN']:.1f}")))
                         if r["yielded"] else ("–",) * 6)) for r in tables["Yielding"].rows], (1.5, .9, 1.3, 1, 1, 1, 1.1, 1, 1.1))
        self.heading("Energy and checks")
        self.figure("10_Energy")
        show = lambda v, style: "" if v is None else format(v, ",.0f") if style in ("0", "#,##0") else f"{100 * v:.3g} %" if "%" in style else f"{v:.2f}"
        self.table("Checks of the run and of the building response", ("Check", "Basis", "Value", "Limit", "Result"),
                   [(r["check"], r["reference"], show(r["value"], r["style"]), show(r["limit"], r["style"]), r["result"].capitalize() if r["result"] != "OK" else "OK") for r in tables["Checks"].rows], (3, 3.4, 1, 1, 1.5), (0, 1, 4))
        if "Run time" in tables:
            self.table("Steps, iterations and computer time", ("Part of the record (s)", "Steps", "Iterations per step", "Most iterations", "Solving per step (s)", "Recording per step (s)", "Hours"),
                       [(f"{r['from_s']:.0f} to {r['to_s']:.1f}", f"{r['steps']:,}", f"{r['mean_iterations']:.1f}", f"{r['most_iterations']}", f"{r['solver_s_per_step']:.2f}",
                         f"{r['recording_s_per_step']:.2f}", f"{r['hours']:.2f}") for r in tables["Run time"].rows], (1.8, .8, 1.2, 1.1, 1.3, 1.4, .8))
        self.heading("Limits of this run")
        self.bullets(_limits(run))
        self.heading("Sources")
        self.table("Clauses of NBC 105:2025 behind the settings and checks, with printed pages", ("Used for", "Clause", "Page", "Title", "Table, figure or equation"),
                   [(c.use, c.label, c.page, c.title, c.item or "–") for c in report_sources.CLAUSES], (3, 1.6, 1.1, 2.8, 2.6), (0, 1, 2, 3, 4))
        self.heading("References", 2)
        for k, p in enumerate(report_sources.PAPERS, 1):
            self.text(f"[{k}] {p.citation} {p.link} Used for: {p.use}. Part used: {p.where}.")
        self.doc.core_properties.title = f"{run['layout']} nonlinear time history report".strip()
        self.doc.core_properties.author = ""
        self.doc.save(str(path))


# --- one call for all outputs -----------------------------------------------------------------------------------------------

def build(folder, target=None, *, workbook=True, word=True, run=None):
    """Write the figures, the Excel workbook and the Word report of one run, and return their folder.

    ``run`` is the run when it is loaded already. It then holds the tables and the list of figures.

    [REF docs/source/components/nonlinear_time_history/run_report.py.md]
    """
    run = run or result_book.load_run(folder)
    run["tables"] = {t.name: t for t in report_tables.build(run)}
    own = target is None
    target = result_book._fresh(target or result_book._next(report_folder.home(run["folder"]), FOLDER))
    (target / "figures").mkdir()
    figures = []
    for name, title, draw in (*result_book.FIGURES, *report_figures.FIGURES):
        figure = draw(run)
        if figure is not None:
            path = target / "figures" / f"{name}.png"
            figure.savefig(path)
            figures.append((name, title, path))
    run["figures"] = figures
    written = []
    for wanted, package, file, make in ((workbook, "xlsxwriter", WORKBOOK, lambda p: _Book(p, run, figures)), (word, "docx", REPORT, lambda p: _Word(run, figures).write(p))):
        if not wanted:
            continue
        try:
            __import__(package)
        except ImportError:
            print(f"[RUN REPORT] The package {package} is not installed, so {file} is left out.", flush=True)
            continue
        make(target / file)
        written.append(file)
    atomic_json(target / CARD, dict(run=result_book._title(run), layout=run["layout"], status=run["result"]["status"], files=written, figures=[n for n, *_ in figures],
                                    tables={n: len(t.rows) for n, t in run["tables"].items()}, missing=report_tables.missing(run["tables"], run), findings=findings(run), limits=_limits(run),
                                    scope=SCOPE, design_acceptance="NOT_VERIFIED"))
    if own:
        report_folder.refresh(run["folder"])
    return target


def member_table(folder, category, name):
    """Save every step of one member with all its actions as a CSV file in the run folder, and return the file.

    ``category`` is beam, column, wall, pier or coupling beam. ``name`` is the ETABS name or the element number.
    A beam that is cut into several elements gives the columns of each element.
    [REF docs/source/components/nonlinear_time_history/run_report.py.md]
    """
    run = result_book.load_run(folder)
    if run["members"] is None:
        raise ValueError("This run did not save the histories of its members.")
    kind = category.strip().upper().replace("_", " ")
    try:
        members, channels, data = run["members"].group(kind)
    except KeyError:
        raise ValueError(f"This run has no histories of the kind {category}.") from None
    tags = next(g for g in run["members"].index["groups"] if g["category"] == kind).get("tags") or [None] * len(members)
    found = [k for k, (m, t) in enumerate(zip(members, tags)) if str(name) in (str(m), str(t))]
    if not found:
        raise ValueError(f"{name} is not a saved {category}. The first names are " + ", ".join(dict.fromkeys(str(m) for m in members[:20])) + ".")
    columns = {"time_s": run["members"].time}
    for k in found:
        columns |= {(f"E{tags[k]}_{c}" if len(found) > 1 else c): np.array(data[:, k, n]) for n, c in enumerate(channels)}
    target = report_folder.home(run["folder"]) / "MEMBER_HISTORIES"
    target.mkdir(parents=True, exist_ok=True)
    path = target / (re.sub(r"[^\w.@-]+", "_", f"{kind.capitalize()}_{name}") + ".csv")
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows([f"{v:.7g}" for v in row] for row in zip(*columns.values()))
    return path


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/run_report.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", type=Path, help="Folder of one finished, stopped or running run")
    parser.add_argument("--no-excel", action="store_true")
    parser.add_argument("--no-word", action="store_true")
    parser.add_argument("--member", nargs=2, metavar=("KIND", "NAME"), help="Only save the history of one member, for example --member beam 742")
    args = parser.parse_args(argv)
    if args.member:
        print(f"[OUTPUT] {member_table(args.run, *args.member)}", flush=True)
        return 0
    print(f"[OUTPUT] {build(args.run, workbook=not args.no_excel, word=not args.no_word)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
