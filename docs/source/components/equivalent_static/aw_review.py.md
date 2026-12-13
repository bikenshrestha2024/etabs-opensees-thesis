# aw_review.py

[REF NBC 105:2025 wall index Aw for the empirical period]

Named-reviewer sign-off for Aw. The ESM tool keeps `wall_aw_code_accepted = False` unless `ESM_Aw_Review.json` (next to the story-weight inputs, or the path in env `OPENSEES_AW_REVIEW`) is a complete sign-off for exactly the Aw-X, Aw-Y and height in use.

| Function | Purpose |
|---|---|
| `validate_review(review, aw_x, aw_y, h)` | decision `ACCEPTED_FOR_NBC105`, real reviewer name, ISO date, source note, values match to 1e-6 relative |
| `find_review(folder, env)` | env override first, then the file in the folder |
| `evaluate(aw_x, aw_y, h, folder)` | `(accepted, record)`; rejected or absent gives `False` plus the reason |
| `write_review(path, ...)` | new file only; refuses to overwrite |

CLI: `python -m components.equivalent_static.aw_review --out ESM_Aw_Review.json --reviewer "<name>" --note "<what was reviewed>" --aw-x 2.07317452 --aw-y 2.20308033 --height-m 95`

Limitations: it records a person's decision, it does not check the walls; a changed Aw or height invalidates the sign-off. ESM stays comparison-only for H = 95 m (NBC 105 3.2.1) regardless of Aw.
