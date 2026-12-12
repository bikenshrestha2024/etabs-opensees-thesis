"""Open the literature material provenance catalog.

Owner: components/validation/material_catalog.py
Inputs and outputs: Inspect cited profiles and native material definition exports.
Limitations: Published specimen values do not certify project assignments.

Workflow ID: literature_material_profiles
[REF docs/programs/04_LITERATURE_MATERIAL_PROFILES.md] Launcher usage and engineering scope.
"""
from pathlib import Path
import sys,tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parent))
from components.validation.material_catalog import launch
if __name__=='__main__':
 root=tk.Tk();root.withdraw();window=launch(root);window.protocol('WM_DELETE_WINDOW',root.destroy)
 import os
 if os.environ.get('OPENSEES_GUI_SMOKE')=='1':root.after(1500,root.destroy)
 root.mainloop()
