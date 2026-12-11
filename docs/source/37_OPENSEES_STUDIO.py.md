# Module 37 entry point

[`37_OPENSEES_STUDIO.py`](../../37_OPENSEES_STUDIO.py) opens the standalone
workbench. `--export` preselects a saved assembly. `--model-sha256` binds that
selection when Studio links back to its thesis analyses and results. With no
arguments, the workbench offers a folder picker.

The [case workbench](components/ui/opensees_studio_module.py.md) owns the input
picker, the Studio viewer process, and links to existing analysis windows. The
numbered wrapper defines command-line arguments and opens that workbench.

[Module 37 setup and workflow](../programs/OPENSEES_STUDIO.md)
