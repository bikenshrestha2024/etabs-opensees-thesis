# Retired main launchers

These are byte-exact historical source copies. Start the workbench from the repository root with [01_MAIN_GUI.py](../../01_MAIN_GUI.py). To use any original startup name listed below, run `python tools/run_workflow.py OLD_FILENAME.py` from the complete checkout.

For the later numbering migration, use the [filename map and archived snapshots](20261204_numbering_baseline/README.md). [Repository archive index](../README.md)

Baseline: `78b98668e97ad240b9588927e097a13099ec5d56`.

| Original root path | Archived path | Git blob SHA |
|---|---|---|
| `01.py` | [01.py](01.py) | `f806dc039466be88fe117d9be43dca08b5640b65` |
| `01_WORKFLOW_START.py` | [01_WORKFLOW_START.py](01_WORKFLOW_START.py) | `a24a59e98a8bb69263a1b956dd219586069425ca` |
| `01_START_ETABS_TO_OPENSEES.py` | [01_START_ETABS_TO_OPENSEES.py](01_START_ETABS_TO_OPENSEES.py) | `eb729fe539857b6dd06fe5b87baeb0dc3a581c9b` |
| `RUN_ETABS_TO_OPENSEES.py` | [RUN_ETABS_TO_OPENSEES.py](RUN_ETABS_TO_OPENSEES.py) | `e3a106e7e3e1c6aee12246f059d555967418de5b` |

The corrected startup runner's Git blob is now the canonical main GUI entry; the former GUI wrapper remains in Git history at blob `b6467c62697fe227a0bc856fd4cf94d39e03301f`. The internal V116 facade and numbered analysis tools remain unchanged. Exported-runtime repair generates a project-specific entry targeting `OpenSees_Runtime_V118/01_MAIN_GUI.py`. Existing local snapshots are not deleted.

Isolated Python subprocess verification against exact Git blobs: baseline standalone launcher failed seven cases; consolidated launcher passed seven cases (parent startup/log/project context and six child exits); compilation passed. Native Windows GUI and full repository CI are separate gates. No engineering parameters, workbooks or solver equations changed.
