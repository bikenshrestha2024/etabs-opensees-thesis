# test_core_trial.py

Exercise the larger beam with a missing override, a valid section and a stale assembled name. Keep release and wall-edge exclusions active.

The [opening study](../components/model/core_trial.py.md) tests preserve brace midpoints and floor areas, reject a missing panel and check that an adjoining member is counted once across both methods.

Regression cases include the lower chord V, V10_7 wall-area values under both thickness schedules, and old site overrides.

The chevron fixtures check real apex continuity, reversed connectivity, missing arms and legs, FVD host preservation, the optional wider steel section and both NBC slenderness rules.

## Recorder audit and stiffness review

The compatibility test checks the 0.10 J candidate and rejects stale IDs after releases or contact with a wall.

## Section sizing and source wall

Check geometry and shear separately on a 600 mm wall, compare changed widths only in sizing studies, reject altered releases or area in equal-area trials and detect incorrect node weights even with matching totals.

The citation test checks both NBC page conventions, table and figure numbers, DOI matching, HTML links and the CSV round trip.

- Explicit coupling beams must replace every opening shell that has a stiffness factor.
- One X thickness must match its coupling beams, and the transfer storey must match the other Y walls.
- X, V and inverted V take the same tube. The brace behind a damper is not resized.
- The layout comparison uses the 12 m wall with its doors for the length rule and leaves coupling beams out of it.
- Named floors keep the 600 × 800 mm beams, and no other property changes there.
- Aw follows the door width and the whole 12 m wall. A pier with two thicknesses, or a trial with an earlier wall area, is refused.

## Exported-size control and coupling check

Check native SHS property preservation and reject invalid torsion. Exercise trial options and storey thickness checks.

## Ribs on the braces

Ribs add area, weight and bending stiffness to the active braces and appear in the section name. The tube size, beams and the steel that stands for the weight of a damper stay the same. A rib without thickness is refused.

The plain 350 × 16 mm tube keeps the rounded section of the export. With ribs it is rebuilt with sharp corners like the other tubes.
