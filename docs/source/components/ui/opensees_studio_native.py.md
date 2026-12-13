# Native Studio analysis and results panels

[Source](../../../../components/ui/opensees_studio_native.py) · [Module 37](../../../programs/OPENSEES_STUDIO.md)

The source launch runs the upstream desktop window in a separate process.
The adapter adds Thesis runs and Thesis results actions to its Analysis
and Results ribbon sections. The tested source versions are ogunc v0.0.93
and sumonrh v1.0.34-alpha. Vendor files and packaged executables stay outside
the thesis source tree.

The adapter verifies the exact review project bytes and assembly fingerprint
before opening it. The panel follows the six thesis stage folders with a
background manifest reader. Local results are checked again when selected.
Editing or switching the Studio model clears the run list. The panel displays
solver statuses, bounded CSV and JSON/text previews, and links to the full
recorders, reports, logs and workbooks.

The native Studio solver still owns its own cases. The linked panels display
the original saved thesis results using their recorded fields and units.
The OpenSees review model can include inactive FVD review devices.
