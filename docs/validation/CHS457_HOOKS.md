# CHS457 exterior beam hooks

[Calculation](../../components/nbc105/chs457_hooks.py) · [Source guide](../source/components/nbc105/chs457_hooks.py.md) · [Previous projections](CHS457_DETAIL.md) · [By storey](../../REPORTS/STUDIES/CHS457/Hooks/Summary.csv) · [By end](../../REPORTS/STUDIES/CHS457/Hooks/Ends.csv) · [Joint constraints](../../REPORTS/STUDIES/CHS457/Hooks/Conflicts.csv)

## Decision

Keep the existing 480 × 1000 mm beam and 1100 or 1250 mm column sizes for comparison. **The new paths remain proposals.** The M45 CHS457 study has one common schedule, 550 exterior beam ends at 350 joints across 25 storeys. Each layout uses this same geometry. The 22 roof ends have the same development requirement. The 36 roof exceptions in the joint report concern column-to-beam strength only.

| Screening case | Projected extra dead load per layout | Result |
|---|---:|---|
| Original stub envelopes | 1,705.2 kN | Projection check only |
| Compact returns at the original face depths | 1,534.8 kN | 338 shorter stubs. Vertical bar paths obstruct 244 ends and touch another 36. |
| Extra layers and staggered corner bars | 1,724.4 kN | The centroid changes at 408 ends. The largest inward shift is 172.2 mm. |

Gross weights assume a full 480 × 1000 mm extension and 25 kN/m³. The alternatives replace one another. An analysis using the old gravity and mass has no allowance for these additions. Before adoption, recalculate bar effective depths, joint transfer, member interaction, confinement and full gravity, mass, periods and seismic actions. A shift inward can materially reduce bending resistance. Preserve the original Revit envelopes as a separate coordination reference.

## Basis and geometry

[Nepal NBC 105:2025, Seismic Design of Buildings in Nepal](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=95), Annex A §4.4.2, printed pp. 72–73, Eqs. 4.4.2(a) and (b), Figs. 4-11 and 4-12. Read the printed inequality in (b) as a lower bound of column depth minus concrete cover. Use the greater of that quantity and fy db / (4.85 √fck) for the largest longitudinal diameter at that end. Use 40 mm column cover, Fe500 and M45 for the beam and column. The 12db return is a straight length after the bend. The 36db straight-bar rule in §4.4.3, Table 4.3, p. 74, is a distinct check. Figure 4-12 allows an exterior stub when necessary. Confinement still needs to be detailed under §§4.3 and 4.4.1.3. The 8db inside mandrel, 10 mm clearance at the start of the bend and 25 mm extension increments are project trial choices.

The initial compact calculation keeps the nominal beam-face steel depths from the strength check, with 25 mm cover and a 16 mm hoop allowance. It tests every order of the return planes while nesting inner bends inside outer bends. The 90° centre-line radius is 4.5db. The first tangent lies beyond the column face, with at least 58 mm margin over the project development requirement. Reserve 40 mm and a 16 mm link at the exterior stub end. The centre-line offsets in the table start at the outer column face, top layers from outer to inner followed by bottom layers in that same order.

For parallel bars, retain clear spacing at least the larger diameter and 25 mm, consistent with the existing project screen for 20 mm aggregate under IS 456:2000 §26.3.2. Check the actual aggregate. Opposing returns may share a plane only when their tips clear vertically. Otherwise separate their planes. A tip that reaches an opposite bend must pass beyond its bounding rectangle. The reported hook gap is a conservative bound capped at 25 mm. No bundles or shortened tails are used.

## What must still be coordinated

The transverse search projects all column bars of both adjoining storeys through each joint. It uses the prior [independent ring trial](../source/components/nbc105/size480_cages.py.md), preserving counts and diameters. A vertical bar is an obstacle over the entire joint depth. This is conservative at bar cutoffs. Check actual laps and couplers. A negative transverse clearance marks an overlap under this layout.

At the 200 paired corners the equal face depths place the orthogonal layers on intersecting paths. The extra-layer alternative orders the two directions independently at top and bottom and reserves 25 mm between layers. It searches up to four layers per face, keeping total bar count and diameter. The busiest layer defines the available transverse lanes. For shorter rows use a subset of those lanes. The reduced-depth trial reports positive nominal clearance to the assumed vertical bars at every end. Two ends reach only 3 mm between crossing bars, on storey 13 at beams 303 and 311. The other 548 reach at least 5 mm. These are diagnostic thresholds with no construction tolerance or code-acceptance credit.

Through bars at 150 other joints still require individual coordination. The study omits side bar routing, hoops and crossties as solid obstacles, plates, splices, gussets, slab bars, tolerances and bend bearing. It does not confer acceptance of a built cage, certify hook confinement or change any OpenSees material, load or history.
