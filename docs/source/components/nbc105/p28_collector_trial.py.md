# P28 plate keys and coupling-beam anchorages

[Calculation](../../../../components/nbc105/p28_collector_trial.py) · [Tests](../../../../tests/test_p28_collector_trial.py) · [Earlier anchorage](../ui/p28_anchorage.py.md) · [Four-edge model](p28_plate_path.py.md) · [Free-edge model](p28_connectors.py.md)

**Research screen only. No connector or revised cage is released.** These results apply to the saved P28 study. The newer CHS, deeper-beam and movable-outrigger models need their own force extraction and detailing checks. The new bars and keys do not enter any building mass, response or design result.

Run in the project Python environment from the repository root.

```python
from components.nbc105.p28_collector_trial import build

build("../outputs/Common480_SHS350x16_R90x14_P28",
      "../outputs/P28_Move/Review/Collectors")
```

The reader verifies the P28 linear and joint file hashes, seven model identities, 225 common plate panels per building, 100 explicit unplated coupling beams, and the common reinforcement schedule dated 20261226_093822. Geometry is in global mm. Forces are in kN. Each tower is counted once. Avoid adding the mass of these alternative keys to the mass of earlier stud options.

## Anchorage finding

The previous roof revision left 128 of 200 inclined cages less than 25 mm from the assumed outer wall reinforcement envelope. The trial below has zero such gaps and a minimum gap of 26 mm. It changes 184 cages per tower relative to the roof trial. The minimum clearance to a perpendicular steel return after projecting cage height is 107.56 mm. A box around each cage must stay within half a storey less 25 mm. Opposite directions lie in separate concrete leaves. The maximum required-to-proposed diagonal area is **0.995725** on the saved forces. Proposed longitudinal steel displaces about 110.77 kN net extra weight, excluding ties and fabrication details.

[Department of Urban Development and Building Construction, NBC 105:2025, Seismic Design of Buildings in Nepal](https://dudbc.gov.np/pages/building-code/), Annex A §§4.3, 5.5(2–3), Table 4.3, Fig. 5-1, printed pp. 67–70, 74 and 78–80, provides the basis for [diagonal steel and hoops](rc_section_design.py.md) and [development](reinforcement_design.py.md). In each direction, design shear or 2|M|/span, whichever is greater, acts with |N|. Equilibrium adds |N|/cos θ to V/sin θ in the area numerator, divided by 1.74fy with unit conversion. The axial term and independent force maxima are modelling assumptions. Fe500 development in the saved M45 case uses 1.5 × 36db.

The trial checks D16, D20, D25, D32, D36 and D40 diagonals. Sixteen demanding headers use two columns by seven rows of D36 per diagonal, 23.75°, 1,944 mm straight extension, 132 × 492 mm outside cage, three overlapping D12 hoop sets at 36 mm pitch. Sets surround rows 1–3, 3–5 and 5–7. A nominal 18 mm longitudinal stagger leaves only 6 mm between adjacent D12 surfaces where they overlap. Hoop area, leg length and projected geometry were screened. The arrangement remains very congested. Hook paths, tie bending radii, aggregate placement, wall bars and splitting resistance require a detailed layout. The clearance screen does not establish bond, confinement, capacity protection or cyclic performance.

## Four alternative embedded keys

The trial replaces headed studs with welded cruciform keys carrying square caps on both faces of a central 28 mm steel plate within the existing 600 mm wall. Each blade spans the cap width. Coordinates exclude intersecting cage envelopes and perpendicular plate returns with 25 mm extra clearance. X keys have priority and Y rows retreat from those returns. Grid pitches below are minimum distances. Actual spacing can increase after the exclusions. The masks omit weld toes, construction tolerances, other reinforcement, load-spreading plates and embedded columns.

At an assumed cylinder strength of 25 MPa and 2 mm local bow the four-edge upper-load screens give these per-tower results. The 35 MPa trial is also tabulated in Summary.csv. Neither strength is a specified conversion of M45.

| Key | Cap side × thickness, mm | Blade thickness × projection, mm | Pitch, mm | Keys | Net weight, kN | Pressure sum | Collective ratio | Cap flexure |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| K100 | 100 × 14 | 20 × 60 | 160 | 217,364 | 4,025 | 3.940 | 0.943 | 2.080 |
| K140 | 140 × 16 | 28 × 75 | 200 | 134,560 | 5,899 | 1.970 | 0.761 | 1.539 |
| K180 | 180 × 20 | 40 × 90 | 250 | 87,490 | 8,192 | 1.197 | 0.674 | 0.969 |
| K220 | 220 × 25 | 40 × 80 | 310 | 56,692 | 7,343 | 0.753 | 0.770 | 0.569 |

**K220 depends on developing all four edges.** The prescribed shear field gives a peak of 46.78 kN per key. The independent free-edge test loads only the RC leaves at the top and fixes the steel base. It reaches 921.42 kN on a 2 m panel against the 149.18 kN bearing estimate. K180 similarly reaches 896.09 kN. This separate test changes both loading and restraint. It shows how the load path matters and cannot establish a lower or upper bound on the actual structure.

With K220 the peak perimeter line force is 6.396 kN/mm. A continuous 32 mm receiving section with Fy 345 MPa, Fu 460 MPa gives a pure-shear index of 0.966. A 30 mm receiver gives 1.030. These numbers assume intact sections and matching complete-joint-penetration welds. The receiving section is distinct from the unchanged 28 mm web. Expected local transfer exceeds nominal web yield. Verify stress redistribution, plate termination, combined actions, joint deformation and weld qualification.

## Calculation basis and limits

- American Institute of Steel Construction, [ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181), §§D2.7–8 and H6.5–6, pp. 9.1-34–35 and 126–127. Internal bearing takes a 25% seismic reduction. No bond, friction or concurrent stud credit is used. A web-only target of 0.6 Ry Fy t b with Ry = 1.1 and Fy = 345 MPa avoids claiming a smaller expected RC limit. Separate anchorage tension, stability, force-transfer and development checks remain necessary. The complete H6 system has yet to be established for this building.
- American Concrete Institute, [ACI CODE-318-25, Building Code for Structural Concrete](https://www.concrete.org/store/productdetail.aspx?ItemID=318U25), §§17.11.1.1, 17.11.1.1.9, 17.11.2.1.1, Tables 21.2.1 and 22.8.3.2, pp. 301–304, 431 and 470. The nonstandard crossed key uses pressure p = 0.65 × 0.75 × 0.85 f′c without enhancement. Effective shear bearing area = (a − t) min(h, 2t) and cap bearing area = (a − t)², for cap side a, blade thickness t and projection h. These are analogies and require independent substantiation. No shear-lug approval is implied.
- American Institute of Steel Construction, [ANSI/AISC 360-22, Specification for Structural Steel Buildings](https://www.aisc.org/2022spec), §§I8.3 and J4.2 and Table J2.5, pp. 16.1-117–119, 131 and 145–146. Receiver screening follows the linked perimeter study. Do not apply headed-stud design resistance to these keys.
- The single-strip pull sensitivity 2π√2 q δ uses q = 6.3756 kN/mm and bow δ = 1 or 2 mm. Add eccentric tension 2Vh/a using a trial lever arm a/2. Pressure sum = shear bearing ratio + tensile bearing ratio, a diagnostic indicator. A cap cantilever strip and elastic root with combined biaxial bending, shear and direct tension are compared with 0.9Fy. Collective ratio divides the target by the sum of isolated shear bearing estimates. It ignores group losses and interrupted grids. None of these indices replaces cyclic load-slip tests or a group breakout check.
- The perimeter solution uses elastic point stiffness 100 and 400 kN/mm and edge stiffness 40,000 and 70,000 kN/mm per metre. These are hypotheses. Refinement halves the mesh intervals in each controlling key and edge case. The largest paired changes were 2.32% for key force and 0.52% for line force, rounded upward. A local weld stress convergence study remains open.

## Output map

- **Summary.csv** contains M0–M6 envelopes, four alternatives, two pressure strengths and two bows. Shared geometry produces repeated upper-target values. Saved actions vary by layout.
- **Anchorage.csv** gives 200 oriented cages, bar groups, hoop sets, longitudinal centres, usable margins and old gaps per common tower.
- **Locations.csv** gives 225 panels per key. The active bit string uses negative then positive normal face. Within a face, read ascending z and then ascending local horizontal coordinate within each row. Start at origin plus x0 and base plus z0 and step by dx and dz. Zero means excluded. These trial coordinates are unsuitable for fabrication.
- **Mesh.csv**, **Free_ends.csv** and **Receiver.csv** separate elastic fixture, free-end and pure-shear receiver results.
- **Saved_actions.csv** retains independent peak force, edge and slip envelopes. It uses 6,300 paired steel ESM cuts in B75P75 and B90P90 plus 28,125 RC proxy cuts across the available P28 and alternative cases, including ESM, MRSM and gravity. Only M1 and M6 have B75P90 and B90P75 data. The RC proxy assigns a concrete cut magnitude to the steel fixture without reconstructing total shear. K220 peaks are 4.34 kN for the steel cuts and 9.61 kN for RC proxies. The table fixes 35 MPa and 2 mm bow. The files contain no separate MRSM steel vector or new nonlinear result.

Before adoption verify actual concrete properties, in-plane and out-of-plane stiffness, web buckling with missing rows, concrete group breakout and pryout, confinement, local plate flexure and weld fatigue, foundation load path and cyclic performance. Recompute net mass and rerun each building with the selected connection and actual outrigger station. The nominal key weights exclude welds, assembly steel, hoops and boundary members.

## Revit coordination sample

`K220_research_sample.ifc` shows one instance of pattern K220-15, which controls the free-end test. It is an isolated research sample. Link at shared origin without also showing the same web from any other steel or stud overlay. The model uses IFC2X3 metres. The companion `K220_research_sample.csv` gives the centres, sizes and identifiers in global mm. X runs from 6,000 to 8,000, the web centre is at Y = 12,000, and the steel extends from Z = 26,600 to 30,400 in storey 8.

The 469 IfcPlate solids comprise one 28 mm web, 117 caps, 117 continuous vertical blades and 234 horizontal half-blades. The horizontal half-blades terminate at the vertical blade faces to avoid duplicate crossing volume. The geometry leaves 27 positions vacant. No surrounding concrete, cages, welds, returns or perimeter steel are shown. The 46.78 kN four-edge maximum relies on all four perimeter springs and occurs on another pattern. The free-end result of 921.42 kN for this sample precludes accepting the detail without a proven load path.

Independent checks using IfcOpenShell 0.8.3.post2 returned zero schema or EXPRESS validation findings. Tessellated world coordinates for all 469 plates matched the index within 0.000001 mm. These checks do not establish how Revit imports the file or certify structural adequacy.
