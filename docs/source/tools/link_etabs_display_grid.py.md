# Capture and link the native ETABS display grid

[Source](../../../tools/link_etabs_display_grid.py)

Run the command from the repository root in the project's Windows Python environment.

```text
python -m tools.link_etabs_display_grid "<saved ETABS export folder>" --etabs "<installed ETABS.exe>"
```

The tool reads the case's original EDB path from its source manifest, verifies the EDB fingerprint, and opens a temporary copy through the installed ETABS COM API. It reads the source grid without running ETABS analysis or saving the copy. The case-local sidecar is an optional display input for [the converter and both linked Studios](../components/ui/etabs_grid_display.py.md).
