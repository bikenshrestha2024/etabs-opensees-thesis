"""Open the component results viewer.

Owner: components/validation/research_results_gui.py
Inputs and outputs: Select existing component result folders and inspect their records.
Limitations: Displaying results is not independent numerical verification.

Workflow ID: component_results
[REF docs/programs/08_COMPONENT_RESULTS.md] Launcher usage and engineering scope.
"""
from pathlib import Path
import sys,tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parent))
from components.validation.research_results_gui import launch
if __name__=='__main__':
 root=tk.Tk();root.withdraw();window=launch(root);window.protocol('WM_DELETE_WINDOW',root.destroy)
 import os
 if os.environ.get('OPENSEES_GUI_SMOKE')=='1':root.after(1500,root.destroy)
 root.mainloop()
