"""Layout of the nonlinear run form. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
import json
import tkinter as tk
from collections import defaultdict
from tkinter import ttk
from types import SimpleNamespace

import pytest

from components.ui import studio_damped_nltha as studio


def test_no_two_fields_share_a_place(tmp_path):
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        window.withdraw()
        root = tmp_path / "Study" / "M1"
        root.mkdir(parents=True)
        config = root / "Config.json"
        config.write_text(json.dumps({"outrigger_layout": {"variant": "M1", "damped": False}}), encoding="utf-8")
        tab = ttk.Frame(window)
        studio.build_tab(tab, SimpleNamespace(root=root, config_path=config, model_path=config, model_sha256="0" * 64), dict, lambda action: action)
        form = next(w for w in tab.winfo_children() if isinstance(w, ttk.Frame))
        places, texts = defaultdict(list), []
        for widget in form.winfo_children():
            info = widget.grid_info()
            text = str(widget.cget("text")) if "text" in widget.keys() else widget.winfo_class()
            texts.append(text)
            for row in range(info["row"], info["row"] + info["rowspan"]):
                for column in range(info["column"], info["column"] + info["columnspan"]):
                    places[row, column].append(text)
        assert "Hinge pinching" in texts
        selector, = [w for w in form.winfo_children() if isinstance(w, ttk.Combobox) and "D80_FIT" in w.cget("values")]
        assert selector.get() == "TESTED"
        assert {k: v for k, v in places.items() if len(v) > 1} == {}
        window.update_idletasks()
        rows = [[b.cget("text") for b in f.winfo_children() if isinstance(b, ttk.Button)] for f in tab.winfo_children() if isinstance(f, ttk.Frame)]
        assert {"Start", "Same bars M0–M6", "Elastic member check"} <= {text for row in rows for text in row}
        assert max(f.winfo_reqwidth() for f in tab.winfo_children()) <= 1100       # no button is cut off on a small screen
    finally:
        window.destroy()
