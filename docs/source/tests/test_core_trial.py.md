# test_core_trial.py

Regression cases include the lower chord V, V10_7 wall-area values under both thickness schedules, and old site overrides.

The chevron fixtures check real apex continuity, reversed connectivity, missing arms and legs, FVD host preservation, the optional wider steel section and both NBC slenderness rules.

## Recorder audit and stiffness review

The compatibility test checks the 0.10 J candidate and rejects stale IDs after releases or contact with a wall.

## Section sizing and source wall

Check geometry and shear separately on a 600 mm wall, compare changed widths only in sizing studies, reject altered releases or area in equal-area trials and detect incorrect node weights even with matching totals.

The citation test checks both NBC page conventions, table and figure numbers, DOI matching, HTML links and the CSV round trip.

- Explicit coupling beams must replace every opening shell that has a stiffness factor.
