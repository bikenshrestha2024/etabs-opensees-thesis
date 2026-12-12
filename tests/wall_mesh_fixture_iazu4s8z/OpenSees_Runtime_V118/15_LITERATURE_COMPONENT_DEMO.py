"""Launch the isolated published-parameter nonlinear demonstration.

Workflow ID: literature_component_demo
[REF docs/programs/09_LITERATURE_COMPONENT_DEMO.md] Launcher usage and engineering scope.
"""
import tkinter as tk
from OpenSees_Literature_Demo_GUI_V137 import launch
if __name__ == '__main__':
    root=tk.Tk();root.withdraw();window=launch(root)
    window.protocol('WM_DELETE_WINDOW',root.destroy)
    root.mainloop()
