# Edge model derivation

The input is a private Export 5 one-metre assembly with matching Shapes.json, Edge_Beams.json and Node_Map.npz from the native modal trial. The derived model is saved separately. The original export has free edges. The synthetic objects 8000001–8000050 describe a proposed modification. No new ETABS IDs, concrete grades or reinforcement designs are inferred.

`patch` retains all existing coordinates and diaphragm masters, adds 118 stations per floor and replaces 48 floor quads with 160 conforming quads per floor. It consumes only complete, uniformly loaded source areas. At transition panels the bilinear shape functions are integrated at four Gauss points. The original area loads, vertical forces and first moments must be preserved before adding beams.

`edge_paths` checks each of 600 new segments for one slab edge and no prior overlapping frame. `apply` appends the new members to preserve brace tags. Each level gets two 6 m beams at X = 8 and 16 m from Y = 6 to 12 m, using the original unreleased 600 × 800 mm main section. The converter's consistent line load includes end couples. The beam weight is 300 m × 0.48 m² × 24.992618 kN/m³ = 3598.936992 kN or 366.864117 t with g = 9.81 m/s². Gross weights include the full slab and full beam sections. Physical overlap and joint quantities require construction details.

`audit_weights` independently sums the gross weights by source object using frame distances and planar quadrilateral vector areas. It checks each load pattern at every loaded joint against the provenance ledger. `integrate` includes nodal couples and the moment of each force about the original global origin. The parent evidence remains in its source directory. The derived data omit obsolete parent weight and mesh audits.
