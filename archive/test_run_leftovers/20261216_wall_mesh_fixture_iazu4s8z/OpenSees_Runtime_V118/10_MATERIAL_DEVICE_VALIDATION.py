"""Open the material and device benchmark workbench.

Owner: components/validation/visual_workbench.py
Inputs and outputs: Select a benchmark; the owner launches native tests in fresh processes.
Limitations: Component benchmark evidence does not certify a full building.

Workflow ID: material_device_validation
[REF docs/programs/06_MATERIAL_DEVICE_VALIDATION.md] Launcher usage and engineering scope.
"""
from components.validation.visual_workbench import launch
if __name__=='__main__':
    win=launch();win.mainloop()
