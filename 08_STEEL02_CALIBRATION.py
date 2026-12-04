"""Open isolated experimental steel coupon calibration.

Owner: components/validation/steel_calibration_gui.py
Inputs and outputs: Select measured coupon data and use the calibration workbench.
Limitations: A fitted coupon is not building-level validation.

Workflow ID: steel02_calibration
[REF docs/programs/05_STEEL02_CALIBRATION.md] Launcher usage and engineering scope.
"""
import tkinter as tk
from components.validation.steel_calibration_gui import launch
if __name__=='__main__':
 root=tk.Tk();root.withdraw();win=launch(root);win.protocol('WM_DELETE_WINDOW',root.destroy);root.mainloop()
