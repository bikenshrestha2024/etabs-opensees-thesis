# 45 — Stress change

Shows where stress is high and where it changes most:

* in every shear wall shell, floor shell, beam, column, brace and outrigger member, and at every node;
* from full gravity (1.0D + 1.0L) to the NBC 105:2025 §3.6 earthquake combinations (ESM and response spectrum);
* between model variants (for example M0 without outriggers against M6, damped or not, or other stiffness
  settings), node by node and element by element.

It also lists the nodes with the largest jumps between adjacent elements (stress concentrations at opening
corners and junctions) and checks every pier cut against the NBC Annex A §5.3 boundary-element trigger
(0.2 fck).

**Elastic screen, not engineering acceptance.** Method, sources and limits:
[stress_change](../source/components/validation/stress_change.py.md).

## Run

The site and period inputs come from the export's own project workbooks, as for the NBC load-combination
results, so no spectrum file is needed.

One building:

```powershell
python 45_STRESS_CHANGE.py --exports 'D:\Thesis\Main export' --out 'D:\Thesis\stress_change'
```

Baseline and variants (the first export is the baseline):

```powershell
python 45_STRESS_CHANGE.py --exports 'D:\Thesis\M0' 'D:\Thesis\M2' 'D:\Thesis\M6' --out 'D:\Thesis\stress_change_M'
```

Compare saved runs again without solving:

```powershell
python 45_STRESS_CHANGE.py --runs 'D:\Thesis\stress_change_M\runs\M0' 'D:\Thesis\stress_change_M\runs\M6' --out 'D:\Thesis\stress_change_M0_M6'
```

* `--modes` (default 30): the response spectrum needs 90 % modal mass below 33 Hz in X and Y, or it stops.
* `--esm-only`: full gravity and ESM only, faster.
* `--no-floors`: leave the floor shells out.
* `--top` (default 50): rows per group in the hot-spot and variant-change tables.

Each export takes about two and a half minutes (146 s measured) on the main building (one eigen analysis, the static cases and one
sample per mode).

## How to read it

* `eq_change`: the largest stress the earthquake adds or removes at a point. Compare storeys and elements with
  `Storey_Profile.csv` and the height figure.
* `COMPRESSION_TO_TENSION`: an element in compression under full gravity that goes into tension in the NBC
  envelope. For walls, check these first, together with `Pier_Edge_Stress.csv`.
* `jump_gravity`, `jump_eq`: a large difference between adjacent elements at a node. This finds stress
  concentrations; its size also depends on the mesh.
* Variants: `Variant_Summary.csv` gives the largest increase and decrease per group;
  `Variant_Changes.csv` and the variant figure show where they happen. Members that exist in only one model
  (the outrigger itself) are counted, not compared.
* All MRSM values are component envelopes: the largest compression and the largest tension at a point do
  not happen at the same time.

## Outputs

See [stress_change_report](../source/components/validation/stress_change_report.py.md) for the full list:
Word report, Excel workbook, CSV tables, height plots, wall elevation and floor plan maps, and variant maps.

## Next steps

1. Stage 2 runs on its own export as above.
2. Stage 3, NLTHA: stress and strain histories of the wall fibres and frame sections through a record, with
   peak and residual values. This is a separate task on the existing runner.
