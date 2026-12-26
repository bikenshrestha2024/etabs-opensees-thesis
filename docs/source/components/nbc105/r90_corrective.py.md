# r90_corrective.py

Tests other bar arrangements at the same member sizes for the R90 study. It changes no model, no saved design and no running analysis. [Results](../../../validation/R90_PLATE_REVIEW.md).

| Function | What it does |
|---|---|
| `roof_case(beam, schedule)` | Lays out two crossing diagonal cages in a roof coupling beam, with the full depth of the hoops, NBC 105:2025 Annex A §§4.3 and 5.5–5.6, printed pp. 67–70 and 78–80. |
| `practical_wall(row)` | Changes two of every twelve 32 mm end bars to 28 mm, Annex A §5.3(2)–(5), printed p. 78. |
| `wall_trials(name, actions, design)` | Checks that change with the load combinations of each layout. |
| `joint_option(trial, design, joints)` | Finds the ties a beam-column joint needs, Annex A §§4.3 and 4.4.1, printed pp. 67–72. |
| `roof_trials(tables, design, actions, name)` | Takes N, V and M from the same end and the same combination. |
| `details(tables, design, payload)` | Lists every trial, also the rejected ones. |

A row with `AREA ONLY`, `ENVELOPE ONLY` or `LINEAR SCREEN ONLY` is a proposal. It is not part of the common bar design.
