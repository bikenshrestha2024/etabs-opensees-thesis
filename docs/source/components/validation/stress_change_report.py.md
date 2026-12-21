# stress_change_report.py — tables, plots, maps, Excel and Word for the stress-change check

[`stress_change_report.py`](../../../../components/validation/stress_change_report.py) turns runs of
[`stress_change`](stress_change.py.md) into files for review.

| File | Content |
|---|---|
| `Summary.csv` | per export: largest wall compression, earthquake change per group (wall, floor, column, beam, brace), elements that go from compression to tension, pier cuts that trigger Annex A §5.3 or go into tension, top node |
| `Element_Stresses.csv` | every element: storey, position, extreme stress under full gravity, ESM and MRSM envelopes, earthquake change, shear, reversal |
| `Node_Stresses.csv` | every wall and floor node: the node metrics |
| `Hot_Spots.csv` | the `--top` highest nodes (and frame members) for each metric: `eq_change`, `change_from_gravity`, `jump_gravity`, `jump_eq` |
| `Pier_Edge_Stress.csv` | every pier cut: extreme compression and tension, Annex A §5.3 flags |
| `Storey_Profile.csv` | per group and storey: count, most compressive, envelope, largest earthquake change |
| `Variant_Summary.csv`, `Variant_Changes.csv` | per variant and group: matched and unmatched items, largest increase and decrease; the `--top` largest changes |
| `Stress_Change_Height.png` | earthquake change per storey and group; wall and column compression, full gravity against the envelope; pier extreme compression with 0.2 fck and 0.15 fck; pier extreme tension |
| `Stress_Change_Walls_eq_change_<export>.png` | elevation of every wall plane coloured by the earthquake change |
| `Stress_Change_Walls_jump_gravity_<export>.png` | the same for the jump under full gravity (stress concentrations) |
| `Stress_Change_Floors_<export>.png` | floor plans (first, middle, worst and top floor; a slab is labelled by the storey it closes) coloured by the floor earthquake change, with the beams; one shared floor scale and one shared beam scale (beams only, so the braces do not hide them) |
| `Stress_Change_Variant_<variant>_vs_<baseline>.png` | wall elevations of the change in earthquake stress, variant minus baseline |
| `Stress_Change.xlsx`, `Stress_Change.docx`, `Stress_Change.json` | all tables with inputs and read-first text; Word summary with the figures; summary JSON |

Map colours use element values averaged from their corner nodes, for a smooth picture. The tables hold the
unaveraged values.
