# lintel_diagonal_geometry.py — Does the diagonal group fit, and what angle does the geometry give

**Python source:** [components/sections/lintel_diagonal_geometry.py](../../../../components/sections/lintel_diagonal_geometry.py)
**Current Git blob SHA:** 652b6c47337ef9e350b55562d18ee173d13dfb46
**Review status:** Source content was inspected for these specific behaviors. Pure geometry; no OpenSees.

## What this file currently implements
`group_layout` lays a diagonal group out as rows of bars across the wall thickness (clear spacing max(db, 25 mm), cover 40 mm and 12 mm tie as labelled defaults) and reports core width and height; `diagonal_angle_deg` gives atan((h - 2e)/ln) with e the face-to-group-centroid distance. For the 2.0 x 1.5 x 0.6 m lintel the proposed 4 to 10 bars of D25 to D32 per group fit across the 0.6 m thickness (at most 8 per row) and give 33 to 34.4 degrees, so the assumed 33 degrees is geometrically consistent and slightly conservative (sin alpha, hence required area, changes by about 4%).

## Explicit assumptions and known deficiencies
- Cover, tie diameter and spacing are not from drawings. The IS 13920 minimum core dimensions (about half the thickness across, a fifth in plane) must be checked against the clause text; this module does not enforce them.
- Anchorage into the piers, the congestion where the diagonals cross the pier boundary reinforcement and confinement are not checked.
