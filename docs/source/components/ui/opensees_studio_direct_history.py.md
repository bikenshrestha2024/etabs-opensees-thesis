# Run the Taylor FVD research history from Studio

[Source](../../../../components/ui/opensees_studio_direct_history.py) · [Native solver](../nonlinear_time_history/taylor_native_research.py.md)

The Tcl-capable edition offers **Dynamic → Time History → Direct time history · Taylor FVD research trial**.
In OpenSeesPy Studio, open **Analyze → Cases…** from the menus or press
**Ctrl+Shift+A**. Select the same entry and choose **Run trial**.
On a linked converted export, choose the registered motion pair, XY or YX, a sample-aligned duration up to one second, and the completed Taylor sizing workbook. The two horizontal components use their registered A/B source files. Pairs that require separate waveform reconciliation or provenance review are subject to the existing solver checks.

Studio starts an OpenSeesPy process from this repository. The process checks the export fingerprints, takes a workbook snapshot, and invokes the shared native 3D research runner in a fresh working directory. The runner applies seismic gravity and activates 20 native Maxwell links for M2 or M4 and 40 for M6 for the diagnostic. The trial uses the research runner's elastic building and nominal device parameters. Full-record response, signed initial earthquake P-Delta and design acceptance require separate evidence.

The worker saves its checked input receipt, workbook snapshot and available output
under `07_NONLINEAR_TIME_HISTORY/RUNS/STUDIO_RESEARCH_ULS` in the owning export.
This makes the run selectable in both native Results viewers and in the GUI's
linked results. A rejected or interrupted numerical trial may have only a
summary and error log. Each launch has a separate run ID and uses the same
publication contract as the GUI.
