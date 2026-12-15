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

The converter and both Studio Results viewers reuse the bounded preview reader to display saved case CSV and JSON artifacts. Selection checks the model and artifact identity through the saved-run discovery path. The preview limits are 250 CSV rows or 192 KiB for JSON, with the complete file available in the case folder.

## W42 wall-only diagnostic

The converter and both Studio Analysis case lists open the same local W42 coupled-wall time-history controls. Saved metrics and signed histories appear in the standard Results viewers on the matching export. See the [model and source guide](../nonlinear_time_history/coupled_wall_history.py.md) for geometry, citations and limits.
