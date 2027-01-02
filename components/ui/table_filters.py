"""One line of filters above a table of the run form: earthquake, direction, layout and other columns.

Every tab uses the same line, so a filter works the same everywhere. A filter offers only values that the table has.
[REF docs/source/components/ui/table_filters.py.md]
"""
from __future__ import annotations

from components.nonlinear_time_history import bar_pack

ALL = "All"
WIDTHS = {"Layout": 5, "Direction": 5, "Storey": 5, "Part": 4, "Result": 8, "Bars": 10, "Earthquake": 12, "Member": 15, "Status": 15, "Check": 34}
ORDERED = "Layout", "Storey", "Part"                                          # the others keep the order of the table


def display(name, value):
    """Label an installed schedule without changing the saved identity. [REF docs/source/components/ui/table_filters.py.md]"""
    return bar_pack.display_name(value) if name in ("Bars", "Schedule") and isinstance(value, str) else value


def kept(rows, choices):
    """The rows that fit every choice. [REF docs/source/components/ui/table_filters.py.md]"""
    selected = {k: display(k, v) for k, v in choices.items() if v != ALL}
    return [r for r in rows if all(str(display(k, r.get(k, ""))) == v for k, v in selected.items())]


def options(rows, name):
    """The values of one column without repeats, numbers in their order. [REF docs/source/components/ui/table_filters.py.md]"""
    found = [v for v in dict.fromkeys(str(display(name, r.get(name, ""))) for r in rows) if v]
    return sorted(found, key=lambda v: (not v.isdigit(), int(v) if v.isdigit() else 0, v)) if name in ORDERED else found


class Filters:
    """A label and a list for each column, and a button that shows all rows again. [REF docs/source/components/ui/table_filters.py.md]"""

    def __init__(self, parent, names, changed):
        import tkinter as tk
        from tkinter import ttk

        self.changed = changed
        self.box = ttk.Frame(parent)
        self.values, self.lists = {}, {}
        for name in names:
            ttk.Label(self.box, text=name).pack(side="left", padx=(0, 3))
            self.values[name] = tk.StringVar(self.box, ALL)
            made = self.lists[name] = ttk.Combobox(self.box, textvariable=self.values[name], values=(ALL,), state="readonly", width=WIDTHS.get(name, 12), height=26)
            made.pack(side="left", padx=(0, 9))
            made.bind("<<ComboboxSelected>>", lambda e: self.changed())
        ttk.Button(self.box, text="Show all", command=self.clear, width=9).pack(side="left")

    def value(self, name):
        """The choice of one column. [REF docs/source/components/ui/table_filters.py.md]"""
        return self.values[name].get()

    def offer(self, rows):
        """Take the values of the rows. A choice stays while the rows still have it. [REF docs/source/components/ui/table_filters.py.md]"""
        for name, made in self.lists.items():
            found = options(rows, name)
            if tuple(made["values"]) != (ALL, *found):
                made.configure(values=(ALL, *found))
            if self.value(name) not in (ALL, *found):
                self.values[name].set(ALL)

    def keep(self, rows):
        """The rows that fit. [REF docs/source/components/ui/table_filters.py.md]"""
        return kept(rows, {k: v.get() for k, v in self.values.items()})

    def choose(self, **choices):
        """Set some choices and show the rows. A space in a name is written as an underscore. [REF docs/source/components/ui/table_filters.py.md]"""
        for name, value in choices.items():
            name = name.replace("_", " ")
            self.values[name].set(display(name, value))
        self.changed()

    def clear(self):
        """Show all rows again. [REF docs/source/components/ui/table_filters.py.md]"""
        for value in self.values.values():
            value.set(ALL)
        self.changed()
