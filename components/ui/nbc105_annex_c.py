"""Shared Annex C local-unit lookup. [REF docs/source/components/ui/nbc105_annex_c.py.md]"""
from __future__ import annotations

from collections import defaultdict
from tkinter import StringVar, Tk, Toplevel, ttk

from components.nbc105.annex_c_zoning import load_table_c1_rows
from components.ui.nbc105_reference import open_source


TITLE = "NBC 105:2025 Annex C · Seismic zoning factor"
ACTION = "NBC105_ANNEX_C_SEISMIC_ZONING"
STUDIO_DESCRIPTION = "Look up the prescribed zoning factor in verified Annex C Table C-1."


def zoning_picker(parent, *, on_apply=None):
    """Select a printed local unit within its district. [REF docs/source/components/ui/nbc105_annex_c.py.md]"""
    panel = ttk.Frame(parent)
    panel.pack(fill="x")
    district = StringVar(panel)
    unit = StringVar(panel)
    status = StringVar(panel, "Select a district and a local unit by their printed names.")
    groups = defaultdict(dict)
    try:
        for row in load_table_c1_rows().values():
            groups[row["district"]][row["local_unit"]] = row
    except (OSError, ValueError) as exc:
        status.set(f"Table C-1 is unavailable. {exc}")

    ttk.Label(panel, text="District").grid(row=0, column=0, sticky="w")
    districts = ttk.Combobox(panel, textvariable=district, values=tuple(groups), width=16,
                             state="readonly" if groups else "disabled")
    districts.grid(row=0, column=1, sticky="w", padx=(6, 16))
    ttk.Label(panel, text="Local unit").grid(row=0, column=2, sticky="w")
    units = ttk.Combobox(panel, textvariable=unit, width=34, state="disabled")
    units.grid(row=0, column=3, sticky="ew", padx=6)
    panel.columnconfigure(3, weight=1)
    ttk.Label(panel, textvariable=status, wraplength=860).grid(row=1, column=0, columnspan=6,
                                                              sticky="w", pady=(9, 1))
    selected = None

    def changed_district(_event=None):
        nonlocal selected
        selected = None
        unit.set("")
        units.configure(values=tuple(groups[district.get()]), state="readonly")
        status.set("Select a local unit from the printed district list.")
        use.configure(state="disabled")

    def changed_unit(_event=None):
        nonlocal selected
        selected = groups[district.get()][unit.get()]
        status.set(f"Z = {selected['value']} · Table C-1 serial {selected['sn']} · printed page {selected['printed_page']}")
        use.configure(state="normal")

    def use_value():
        if selected is None:
            return
        if on_apply is None:
            panel.clipboard_clear()
            panel.clipboard_append(selected["value"])
        else:
            on_apply(selected)

    use = ttk.Button(panel, text="Use verified Z" if on_apply else "Copy Z", command=use_value, state="disabled")
    use.grid(row=0, column=4, padx=(3, 7))
    ttk.Button(panel, text="Open code page",
               command=lambda: open_source(int(selected["printed_page"]) if selected else 100)).grid(row=0, column=5)
    districts.bind("<<ComboboxSelected>>", changed_district)
    units.bind("<<ComboboxSelected>>", changed_unit)
    return panel


def launch(parent=None):
    """Open the verified Table C-1 lookup. [REF docs/source/components/ui/nbc105_annex_c.py.md]"""
    window = Toplevel(parent) if parent is not None else Tk()
    window.title(TITLE)
    window.geometry("980x300")
    body = ttk.Frame(window, padding=18)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Annex C Table C-1 · 753 local units in 77 districts").pack(anchor="w", pady=(0, 12))
    zoning_picker(body)
    ttk.Label(body, wraplength=870,
              text="For listed local units, use the table value as Z under §4.1.4. For a site outside the table, review the official zoning map."
              ).pack(anchor="w", pady=(18, 7))
    ttk.Button(body, text="Open Figure 4-3", command=lambda: open_source(25, occurrence=2)).pack(anchor="w")
    return window


if __name__ == "__main__":
    launch().mainloop()
