# ETABS grid display

[Source](../../../../components/ui/etabs_grid_display.py)

The converter's **ETABS grid plan** shows the native Cartesian grid lines, labels, and the global origin. Import reads the ETABS system origin and rotation, local line ordinates, visibility and label ends. The sidecar in the selected export's Studio diagnostics stores metre coordinates and is bound to both the source EDB and assembled model fingerprints. The overlay is drawn at global Z = 0. Current capture accepts Cartesian grid systems without skew lines. [CSI ETABS API, GetGridSys_2](https://docs.csiamerica.com/help-files/etabs-api-2016/html/a7b1aac4-f8f4-8ea5-3c95-5d307e9d7c4d.htm) · [CSI ETABS API, GetGridSysCartesian](https://docs.csiamerica.com/help-files/etabs-api-2016/html/22061b59-050d-54fd-2ec9-5289e4e010ac.htm)

OpenSeesPy Studio receives its native coordinate and grid definitions alongside the identity Global system. The linked Tcl viewport projects the same world endpoints and label locations after converting metres to its display millimetres. Use the linked Studio launchers to see the explicit global origin and Tcl grid. The overlay uses Studio's display facilities and introduces no analysis nodes, elements, loads or constraints.

Use **Link ETABS grid capture…** in Module 37 to select a native capture JSON for the active export, or run the [ETABS grid capture tool](../../tools/link_etabs_display_grid.py.md) directly. Reopen Studio from the selected export to load the grid in newly generated projects.
