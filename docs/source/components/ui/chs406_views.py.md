# CHS406 placement viewer and exchange

[Exporter](../../../../components/ui/chs406_views.py) · [Local viewer](../../../../components/ui/chs406_views.html) · [Verification and scope](../../../validation/CHS406_VIEWS.md) · [Tests](../../tests/test_chs406_views.py.md)

From the repository root, run the following with the project Conda interpreter.

```powershell
& D:\condaenvs\etabs_env312\python.exe -m components.ui.chs406_views ../outputs/CHS406_NET45
```

The existing sibling layouts in `Common480_CHS406x19_P28` and the pinned mesh export in `Common480_SHS350x16_R84x15_P28` are required. `build(study)` reconstructs the comparison plan and checks each available trial against it. An unfinished layout can be viewed before a trial receipt exists. Its trial hash is then null until the next build. A present but mismatched receipt stops export. Run the command again after all receipts are available.

The writer calls the common Studio and wall split routines, applies the saved FVD axes, checks size groups and maps the linear mesh to the review nodes. It exports only review materials and geometry. Local files go to `CHS406_NET45/REPORTS/ALL_LAYOUTS/Views`. The seven IFCs and their member registers derive from the same saved model inputs. The HTML template embeds coordinates derived from those physical parts. No web connection or browser extension is required. The index supports direct layout links such as `index.html#M6`.

`Views.json` records per-layout model, configuration, solver, node, element and trial hashes, M45 net wall card, group counts and the digest of each generated exchange file. SHA checks establish document identity. See the [limitations](../../../validation/CHS406_VIEWS.md) before interpreting a view. No study input, solver file, installed Studio or Revit project is changed.
