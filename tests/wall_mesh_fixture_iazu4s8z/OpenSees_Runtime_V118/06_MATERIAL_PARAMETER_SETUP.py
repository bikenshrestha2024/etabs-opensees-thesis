"""Open material and device parameter setup.

Owner: components/validation/parameter_gui.py
Inputs and outputs: Use the configuration panels; the owner manages native tests in child processes.
Limitations: Editing parameters does not establish project calibration.

Workflow ID: material_parameter_setup
[REF docs/programs/03_MATERIAL_PARAMETER_SETUP.md] Launcher usage and engineering scope.
"""
import tkinter as tk
from components.validation.parameter_gui import launch
if __name__=='__main__':
 root=tk.Tk();root.withdraw();win=launch(root);win.protocol('WM_DELETE_WINDOW',root.destroy);root.mainloop()
