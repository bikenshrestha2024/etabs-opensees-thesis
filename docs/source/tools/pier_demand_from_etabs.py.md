# pier_demand_from_etabs.py — Pier force envelope and boundary-element stress screening

**Python source:** [tools/pier_demand_from_etabs.py](../../../tools/pier_demand_from_etabs.py)
**Current Git blob SHA:** 5db229cbd4b56f1b309c3794fd796d4f1cc6b308
**Review status:** Source content was inspected for these specific behaviors. Run on the user's Storey_13_Pier_Forces.xlsx; physical validation not executed.

## What this file currently implements
Reads an ETABS "Pier Forces" table (combinations only), takes the largest compression and the largest |V2|, |V3|, |M2|, |M3| per pier and storey, rebuilds each pier's plan section from the connected wall shells of the lowest storey (lintel objects removed; thin segments of the wall thickness), and compares the gross-section extreme-fibre compression with the NBC 105:2025 Annex A 5.3 trigger 0.2 fck (11.16 MPa at fck 55.8).

## Explicit assumptions and known deficiencies
- Pier labels P1-P3 (P1 x 6-8 m left of the opening, P2 x 10-14 m central wall between the openings, P3 x 16-18 m right) are USER-CONFIRMED (2026-12-13). The lowest-storey section is used for all storeys. The ETABS local axes are not in the table. Bar grade Fe500 is also user-confirmed.
- Because the axes are unknown the stress is given as a lower and an upper bound over the two moment-to-axis assignments. The upper bound is not physical (it puts the larger moment on the weak axis); the lower bound puts M3 on the strong axis and is the better estimate.
- Gross section, linear elastic, as Annex A 5.3 asks; corner overlap of the thin segments is ignored. Shear strength, shear-flexure and boundary reinforcement design are not checked. Not acceptance.

## Result on the supplied export
Section (m2, Ix, Iy m4): P1 and P3 6.0, 32.5, 2.35 (C-shape, 10 m of wall); P2 8.4, 54.1, 6.5 (14 m of wall). With the lower bound the stress exceeds 0.2 fck at storeys 1-14 for P1 and P3 and at storeys 1-13 for P2; at storey 1 it is about 35 MPa for P1 (0.63 fck), and the axial force alone exceeds the trigger at P1 storey 1 and P3 storeys 1-2.
