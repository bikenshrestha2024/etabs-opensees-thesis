"""Open nonlinear performance and results review.

Owner: components/validation/nonlinear_performance.py
Inputs and outputs: Inspect saved results through the existing GUI.
Limitations: Performance interpretation requires valid source-bound results and applicable acceptance criteria.

Workflow ID: nonlinear_performance
[REF docs/programs/18_NONLINEAR_PERFORMANCE.md] Launcher usage and engineering scope.
"""
import tkinter as tk
from pathlib import Path
from components.validation.nonlinear_performance import launch
if __name__=='__main__':
 root=tk.Tk();root.withdraw();win=launch(root,Path(__file__).resolve().parent);win.protocol('WM_DELETE_WINDOW',root.destroy);root.mainloop()
