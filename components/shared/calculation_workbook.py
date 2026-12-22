"""Calculation sheets with live formulas for Excel.

Every value of a sheet is a named line (quantity, symbol, value, unit, calculation, source, where used). Formulas refer to other
lines by name, so a changed input recalculates the whole book. Tables hold one record per row with formulas that refer to
columns by name.

Formula notation: ``{name}`` is a named line, ``[key]`` a column of the same table row, ``<Table.key>`` a whole table column,
``<Table.key:other>`` the block from one column to another, ``[key:]`` that column from this row to the end of the table and
``[:key]`` from the start of the table to this row. References are
resolved when the book is saved, so a sheet may use values of a later sheet.

[REF docs/source/components/shared/calculation_workbook.py.md]
"""
from __future__ import annotations

import re

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference, ScatterChart, Series
from openpyxl.chart.label import DataLabelList  # noqa: F401  (re-exported for builders)
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "Arial"
INK, INPUT, LINK = "191919", "0000FF", "008000"
FILL = {"title": "1F3A5F", "head": "2F5D8C", "section": "DCE6F1", "edit": "FFFF99", "note": "F7F7F7"}
STATUS = {"OK": ("C6EFCE", "006100"), "CHECK": ("FFC7CE", "9C0006"), "REVIEW": ("FFEB9C", "7F6000"), "N/A": ("EDEDED", "595959")}
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
LINE_COLUMNS = (("Quantity", 44), ("Symbol", 13), ("Value", 14), ("Unit", 10), ("Calculation", 46), ("Source (document, clause, page)", 46), ("Why and where it is used", 50))
PALETTE = ("257DE0", "F47230", "00B894", "F2A600", "EE7FAC", "008A17", "6A4CE2", "EC4647")


def fill(color):
    return PatternFill("solid", start_color=color, end_color=color)


class CalculationBook:
    """A workbook of calculation sheets and tables.

    [REF docs/source/components/shared/calculation_workbook.py.md]
    """

    def __init__(self):
        self.workbook = Workbook()
        self.workbook.remove(self.workbook.active)
        self.names = {}          # line name -> (sheet title, absolute cell)
        self.tables = {}         # table name -> (sheet title, {key: column letter}, first row, last row)
        self.checks = []         # (sheet title, text, absolute range, source)
        self.index = []          # (sheet title, heading, purpose)
        self.next_row = {}
        self.pending = []        # (sheet, cell, text, row, table name) of formulas still in the notation

    # ------------------------------------------------------------------ sheets and lines

    def sheet(self, title, heading, purpose, *, columns=LINE_COLUMNS, tab=None):
        ws = self.workbook.create_sheet(title)
        self.index.append((title, heading, purpose))
        ws.sheet_view.showGridLines = False
        for i, (_, width) in enumerate(columns, 1):
            ws.column_dimensions[get_column_letter(i)].width = width
        if tab:
            ws.sheet_properties.tabColor = tab
        ws["A1"] = heading
        ws["A1"].font = Font(name=FONT, size=14, bold=True, color="FFFFFF")
        ws["A2"] = purpose
        ws["A2"].font = Font(name=FONT, size=10, italic=True, color=INK)
        ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
        for i in range(1, max(len(columns), 7) + 1):
            ws.cell(1, i).fill = fill(FILL["title"])
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max(len(columns), 7))
        ws.row_dimensions[1].height = 24
        ws.row_dimensions[2].height = 15 * (1 + len(purpose) // 170)
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.oddFooter.center.text = "&A - page &P of &N"
        self.next_row[title] = 4
        if columns is LINE_COLUMNS:
            self._head(ws, 4, [name for name, _ in columns])
            ws.freeze_panes = "B5"
            self.next_row[title] = 5
        return ws

    def _head(self, ws, row, names, start=1):
        for i, name in enumerate(names, start):
            c = ws.cell(row, i, name)
            c.font = Font(name=FONT, size=10, bold=True, color="FFFFFF")
            c.fill = fill(FILL["head"])
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
            c.border = BOX

    def section(self, ws, text):
        row = self.next_row[ws.title]
        for i in range(1, 8):
            ws.cell(row, i).fill = fill(FILL["section"])
        ws.cell(row, 1, text).font = Font(name=FONT, size=11, bold=True, color=INK)
        self.next_row[ws.title] = row + 1
        return row

    def note(self, ws, text, *, width=7, height=None):
        row = self.next_row[ws.title]
        c = ws.cell(row, 1, text)
        c.font = Font(name=FONT, size=10, color=INK)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.fill = fill(FILL["note"])
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=width)
        total = sum(ws.column_dimensions[get_column_letter(i)].width for i in range(1, width + 1))
        ws.row_dimensions[row].height = height or 13.5 * (1 + int(len(text) * 1.08 // total))
        self.next_row[ws.title] = row + 1
        return row

    def line(self, ws, label, symbol, value, unit="", how="", source="", why="", *, name=None, fmt=None, kind=None):
        """One line of a calculation sheet; returns its absolute cell.

        ``kind``: None (input or formula), ``edit`` (yellow, to be chosen by the designer), ``check`` (OK / CHECK / REVIEW).
        """
        row = self.next_row[ws.title]
        cell = f"$C${row}"
        if name:
            if name in self.names:
                raise ValueError(f"Two lines are named {name}")
            self.names[name] = (ws.title, cell)
        formula = isinstance(value, str) and value.startswith("=")
        texts = (label, symbol, value, unit, how, source, why)
        for i, text in enumerate(texts, 1):
            c = ws.cell(row, i, text if text != "" else None)
            c.font = Font(name=FONT, size=10, color=INK)
            c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center" if i in (2, 3, 4) else "left")
            c.border = BOX
        c = ws.cell(row, 3)
        if formula:
            self.pending.append((ws, c, value, None, None))
        elif isinstance(value, (int, float)):
            c.font = Font(name=FONT, size=10, color=INPUT)
        if kind == "edit":
            c.fill = fill(FILL["edit"])
        c.number_format = fmt or ("0" if isinstance(value, int) else "#,##0.000")
        if kind == "check":
            self.status_format(ws, f"C{row}")
            self.checks.append((ws.title, label, cell, source))
        lines = max(1 + int(len(str(t)) * 1.12 // w) for t, (_, w) in zip((label, symbol, "", unit, how, source, why), LINE_COLUMNS))
        ws.row_dimensions[row].height = max(15, 13 * lines + 2)
        self.next_row[ws.title] = row + 1
        return cell

    def gap(self, ws, rows=1):
        self.next_row[ws.title] += rows

    def status_format(self, ws, cells):
        for word, (background, text) in STATUS.items():
            ws.conditional_formatting.add(cells, CellIsRule(operator="equal", formula=[f'"{word}"'], fill=fill(background), font=Font(color=text, bold=True)))

    # ------------------------------------------------------------------ references

    def at(self, ws, name):
        sheet, cell = self.names[name]
        return cell if ws is not None and sheet == ws.title else f"'{sheet}'!{cell}"

    def column(self, ws, table, key, to=None):
        sheet, letters, first, last = self.tables[table]
        cells = f"${letters[key]}${first}:${letters[to or key]}${last}"
        return cells if ws is not None and sheet == ws.title else f"'{sheet}'!{cells}"

    def formula(self, ws, text, *, row=None, table=None):
        """Replace the notation of the module docstring by cell references."""
        text = re.sub(r"\{(\w+)\}", lambda m: self.at(ws, m[1]), text)
        text = re.sub(r"<(\w+)\.(\w+)(?::(\w+))?>", lambda m: self.column(ws, m[1], m[2], m[3]), text)
        if table:
            _, letters, first, last = self.tables[table]
            text = re.sub(r"\[(\w+):\]", lambda m: f"${letters[m[1]]}{row}:${letters[m[1]]}${last}", text)
            text = re.sub(r"\[:(\w+)\]", lambda m: f"${letters[m[1]]}${first}:${letters[m[1]]}{row}", text)
            text = re.sub(r"\[(\w+)\]", lambda m: f"${letters[m[1]]}{row}", text)
        return text

    def resolve(self):
        """Write the cell references of every formula; links to another sheet are green."""
        for ws, cell, text, row, table in self.pending:
            cell.value = self.formula(ws, text, row=row, table=table)
            if re.fullmatch(r"='[^']+'!\$?[A-Z]+\$?\d+", cell.value):
                cell.font = Font(name=FONT, size=cell.font.size, color=LINK)
        self.pending = []

    # ------------------------------------------------------------------ tables

    def table(self, ws, name, columns, rows, *, top=None, source="", freeze=None, start=1, filters=True):
        """Write a table: ``columns`` are dicts with key, head, unit, fmt, width, kind and, for calculated columns, formula.

        ``align="left"`` marks a text column: its cells wrap and set the height of the row. A record may carry its own number
        format under ``<key>_fmt``.
        """
        top = top or self.next_row[ws.title]
        letters = {c["key"]: get_column_letter(start + i) for i, c in enumerate(columns)}
        first = top + 2
        last = first + len(rows) - 1
        self.tables[name] = (ws.title, letters, first, last)
        self._head(ws, top, [c["head"] for c in columns], start)
        self._head(ws, top + 1, [c.get("unit", "") for c in columns], start)
        for i, c in enumerate(columns, start):
            letter = get_column_letter(i)
            if c.get("width"):
                ws.column_dimensions[letter].width = c["width"]
        ws.row_dimensions[top].height = 15 * max(1 + int(len(c["head"]) * 1.15 // c.get("width", 11)) for c in columns)
        wordy = any(c.get("align") == "left" for c in columns)
        for r, record in enumerate(rows, first):
            lines = 1
            for i, c in enumerate(columns, start):
                calculated = c.get("formula") is not None
                value = c["formula"] if calculated else record.get(c["key"])
                cell = ws.cell(r, i, value)
                if isinstance(value, str) and value.startswith("="):
                    self.pending.append((ws, cell, value, r, name))
                numeric = isinstance(value, (int, float))
                cell.font = Font(name=FONT, size=9, color=INPUT if numeric and not calculated else INK)
                cell.alignment = Alignment(horizontal="center", vertical="top" if wordy else None)
                if c.get("align") == "left":
                    cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
                    lines = max(lines, 1 + int(len(str(value or "")) * 1.05 // ws.column_dimensions[get_column_letter(i)].width))
                cell.border = BOX
                cell.number_format = record.get(c["key"] + "_fmt") or c.get("fmt", "0" if isinstance(value, int) else "#,##0.0")
                if c.get("kind") == "edit":
                    cell.fill = fill(FILL["edit"])
            if lines > 1:
                ws.row_dimensions[r].height = 12 * lines + 3
        for c in columns:
            if c.get("kind") == "check":
                self.status_format(ws, f"{letters[c['key']]}{first}:{letters[c['key']]}{last}")
                self.checks.append((ws.title, c.get("check", c["head"]), f"${letters[c['key']]}${first}:${letters[c['key']]}${last}", c.get("source", source)))
        if filters:
            ws.auto_filter.ref = f"{get_column_letter(start)}{top + 1}:{get_column_letter(start + len(columns) - 1)}{last}"
        if freeze:
            ws.freeze_panes = ws.cell(first, start + freeze)
        self.next_row[ws.title] = last + 2
        return letters, first, last

    # ------------------------------------------------------------------ charts

    def scatter(self, ws, anchor, title, x_title, y_title, series, *, width=17, height=11):
        """``series``: (name, x range, y range, style) with style ``line`` or ``points``; ranges are ``(sheet, letter, first, last)``."""
        chart = ScatterChart()
        chart.title, chart.style, chart.width, chart.height = title, 2, width, height
        chart.x_axis.title, chart.y_axis.title = x_title, y_title
        for k, (label, xs, ys, style) in enumerate(series):
            x, y = (Reference(self.workbook[s], range_string=f"'{s}'!${a}${i}:${a}${j}") for s, a, i, j in (xs, ys))
            one = Series(y, x, title=label)
            color = PALETTE[k % len(PALETTE)]
            if style == "line":
                one.marker.symbol = "none"
                one.graphicalProperties.line.solidFill = color
                one.graphicalProperties.line.width = 22000
                one.smooth = False
            else:
                one.marker.symbol, one.marker.size = "circle", 5
                one.marker.graphicalProperties.solidFill = color
                one.marker.graphicalProperties.line.solidFill = color
                one.graphicalProperties.line.noFill = True
            chart.series.append(one)
        self._finish(chart)
        ws.add_chart(chart, anchor)
        return chart

    @staticmethod
    def _finish(chart):
        chart.roundedCorners = False
        for part in (chart.legend, chart.title, chart.x_axis.title, chart.y_axis.title):
            if part is not None:
                part.overlay = False
        chart.x_axis.delete = chart.y_axis.delete = False
        chart.legend.position = "b"

    def save(self, path):
        self.resolve()
        self.workbook.save(path)


__all__ = ["CalculationBook", "FONT", "FILL", "STATUS", "PALETTE", "LineChart", "fill"]
