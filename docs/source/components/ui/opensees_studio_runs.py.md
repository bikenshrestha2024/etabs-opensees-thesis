# Linked analysis results

[Source](../../../../components/ui/opensees_studio_runs.py) · [Module 37](../../../programs/OPENSEES_STUDIO.md)

Both Studio projects reference one local HTML companion for a selected
assembly. The workbench refreshes the report in the background from the
canonical case manifests for Gravity, Modal, ESM, MRSM, linear time history
and nonlinear time history. The report uses the assembly SHA-256 and the
owning export, validates manifest identities, and links to archived artifacts.
GUI outputs registered as separate files carry their own SHA-256. Historical
runs lacking assembly evidence remain available through their stage folders.

The project adapters publish geometry and materials for review. The HTML
links carry the solver evidence from the applicable thesis analysis and use
its recorded status. The FVD review status identifies whether the current
case has a saved solver override or an inactive Studio-only link.
