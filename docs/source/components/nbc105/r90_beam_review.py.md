# r90_beam_review.py

Checks the forces of the coupling beam elements in the written OpenSeesPy scripts of the R90 layouts M0 to M6. The results of the shell models and of the nonlinear runs stay as they are.

| Function | What it does |
|---|---|
| `plan(root)` | Prepares one queue for all seven layouts: the written script, the ULS and SLS combinations with beam elements, compression, and the member review. It stops when a layout has no reviewed script or its wall areas differ from M0. |
| `verified_cases(case, batch, tables)` | Reads the finished runs of one layout. The model, the storey weights, the wall areas, the 32 supports, the 40 modes and the scaling of MRSM to ESM must agree. |
| `initial_pdelta(path)` | Reads the eight signed initial P-Delta cases of IS 16700:2023 §7.2(d) on all 25 floors and returns the largest drift ratio. This is a side reference. NBC 105:2025 is the main standard. |
| `pier_shear(name, actions, design)` | Checks the shear of every pier under gravity, ESM and MRSM with NBC 105:2025 Annex A §§5.1–5.2, printed pp. 76–77. |
| `main()` | Saves the tables of one batch in `REPORTS/ALL_LAYOUTS/Beam_review`. |

Run it from **More tools** in the GUI or in either Studio, or with

```
python -m components.nbc105.r90_beam_review <batch folder>
```

The member forces are first order. The drift with P-Delta is reported in its own column. This is a check of saved results, not a design approval.
