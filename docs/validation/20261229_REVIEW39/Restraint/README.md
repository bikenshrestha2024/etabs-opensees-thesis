# Can the 600 mm wall develop its 55 mm web?

**Hold.** A 55 mm plate leaves 272.5 mm of concrete per face. The 42 P36 intervals used common steel and concrete nodes. Their compatible motion assumes perfect bond. It cannot identify a physical anchor force, certify slip resistance or demonstrate postbuckling restraint.

## Which model is represented

- [Inventory](Checks/Inventory.csv) verifies all 28 Review 38 IFC digests. Each Trial F file has 18 plates at 55 mm, nine each at 50, 45 and 40 mm and 180 at 36 mm. No file uses 55 mm throughout. Each contains one STUD surface style and zero explicit fastener, named hardware or reinforcing-bar entities in the searched classes. This audit covers the exchange files only.
- [Stage](Checks/Stage.csv) separately verifies the seven held U55R39 configurations. Each has 275 plate object assignments at 55 mm over 25 storeys. Their scope excludes hardware mass and retains ideal compatibility. Objects, 225 physical piers and 3,200 shell panels are different counts.
- The source model uses 345 MPa plate yield and 200 GPa modulus. ASTM A572 Grade 50, Ry = 1.1 and Rt = 1.2 are conditional benchmarks for the plate. A 335 MPa alternative tests grade sensitivity. Obtain the actual thickness-specific specification, weldability and mill certificate. Assess heavy-plate toughness where §A3.3 applies to the detail, including its 50 mm trigger for listed uses, 27 J at 21 °C and Frequency P. Verify filler metals, inspection and weld procedure separately. [AISC 341-22 Tables A3.1–A3.2 and §A3.3](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=60)

## Web, edge and boundary

Use [AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) as a supplemental concrete-encased web benchmark. Establish the qualifying steel or composite perimeter and local design basis first. A bar cage alone has no demonstrated path to receive all four plate edges. A double-faceplate concrete-filled wall under H7 is a different system. [H6 commentary](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=454) explains why the web resistance excludes additional RC shear strength.

| Item for M5 Gorkha XY, Y12 at storey 2 | Result or remaining evidence |
|---|---|
| P36 whole-pier demand × project 1.3 | 42,326.10 kN. A single interval sensitivity |
| H6.5b at 345 MPa, 6 m × 55 mm | Nominal 68,310 kN. Conditional design 61,479 kN. D/C 0.68846 |
| H6.5c restraint | Ideal simply supported buckling stress 243.25 MPa vs nominal 207 MPa in Review 38. Actual composite buckling, attachment stiffness, separation and local imperfection remain unverified |
| H6.6c all-edge attachment | Nominal flow 11.385 kN/mm. At uniform pure shear this gives 68,310 kN on a horizontal edge and 45,540 kN on a 4 m vertical edge. Detail continuous welds or slip-critical high-strength bolting and check base metal, net section and load introduction |
| H6.3b and H6.5d boundary | Expected steel alone 75,141 kN. Add RC participating at the relevant displacement. Simple 4 m couple 300,564 kNm, implying 50,094 kN on an ideal 6 m chord before other actions |
| H6.6d anchors | Collective shear target is the lesser expected shear strength of steel and RC. The RC expected resistance is unknown. Check individual local-buckling tension, interaction and overall stability independently |

[Fallback](Checks/Fallback.csv) tests the [F5.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=148) branch referenced by H6.5b for an inadequately stiffened plate. At the optimistic 45° angle the design reference is 0.9 × 0.42 Fy t Lcf. With old forces it requires **5,901.12 mm clear between column flanges**. A 6,000 mm clear width gives 0.98352. At 5,900 mm the ratio exceeds unity. At 335 MPa even 6,000 mm gives 1.01288. Actual clear width, tension field, G2 and framing checks remain open. No fallback credit applies.

[Boundary](Checks/Boundary.csv) uses assumed centreline dimensions. For the same panel F5.4a gives a vertical boundary inertia proxy of 7.275 × 10⁹ mm⁴. The horizontal termination proxy is 55.242 × 10⁹ mm⁴ for a 55 mm jump. Continuity can reduce the jump without eliminating collector forces. Check stiffness, joint moment ratio excluding web action, bracing, highly ductile sections, H5.5b or F5 as applicable, 100 openings and adjoining spandrels, HBE–VBE joints, splices, demand-critical welds, collectors and foundation transfer per §§H6.4–6. No actual boundary section was substituted.

## Anchor tests for D1800_R1600

[Revised options](Revised/Options.csv) and [individual piers](Revised/Locations.csv) use the latest coupling-beam cage schedule. The archived comparator uses the former BEAM800 grid of 239,320 candidate Ø19 shanks across two faces. It assumes 150 mm below a 32 × 10 mm head, installed height 160 mm, Fu = 450 MPa. No supplier approval follows. With a 25 mm working allowance and ±0.1° angular range, 7,760 sites are excluded, including 7,012 possible head overlaps in projection. For the retained sites, 54 piers have excessive interior spacing on at least one face.

The box screen retains a site if the projected distance beyond the cage tip or outside its inclined packet exceeds the 16 mm head radius plus 25 mm. A derivative bound allows for the angle variation. It uses nominal axes and neighbouring floor cages, including the 3.8 m storeys 13 and 25. Projected overlap is a flag for 3D detailing. A retained point is not proof of clearance to hooks, crossing bars, through-plate ties, collar, slab or weld access.

| Alternative after projected exclusions | Retained | Heads in header elevations | Worst steel sum index | Piers with >608 mm on one face |
|---|---:|---:|---:|---:|
| Archived | 231,560 | 1,324 | 0.954 | 54 |
| Reserved100 | 205,704 | 0 | 1.549 | 50 |
| Extended100 | 265,816 | 55,312 | 0.746 | 150 |
| Offset105 | 250,374 | 48,006 | 0.811 | 150 |

The new grids retain previous Y positions and redistribute X sites. The 100 mm option reserves the revised header band or extends through it as indicated. [Staggered trials](Offset/Options.csv) offset one face vertically by half a pitch rounded down. At 105 mm pitch and 52 mm offset the projected two-face interior spacing bounds are 408.33 mm horizontal and 157 mm vertical. Individual faces still reach 1,350 and 1,050 mm. All 150 X piers need local restraint detailing. At storey 13, X12 central pier, 215 exclusions leave 1,025 heads including 507 in the header zone. The 25 mm clearance assumption has only 0.092 mm global surplus. The 250,374 heads weigh an estimated 99.4 t gross before collars, displaced concrete or supports.

The 608 mm comparator is 32 diameters. Evaluate each face independently. Opposite-face support cannot be credited without a validated mechanism. Even moving a 136 mm packet against its 84 mm outer reservation leaves just 52.5 mm between the packet and plate, insufficient for a directly overlapping 160 mm anchor. Revise the load path around the obstruction. Substituting shorter studs requires new embedment, joint, weld and concrete checks. The [manufacturer assessment](https://koeco.net/media/pages/unternehmen/zertifikate/5a45ed317a-1732017536/eta-03-0039-8.06.01-337-14-e.pdf#page=8) is an additional comparator for 100 mm pitch, without assumed cyclic qualification.

## Why a steel sum cannot release this wall

The index divides full expected steel shear by the sum of ideal shank ceilings. The project assumption gives 0.75 × 0.65 × 450 × π19² / 4000 = 62.20 kN per stud. [AISC 341-22 D2.8](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=89) sets the diameter limit and seismic reduction. The prior project used [360-22 I8.3](https://www.aisc.org/2022spec). Its steel factors were cross-checked against the [available 2016 equations](https://www.aisc.org/globalassets/aisc/publications/standards/a360-16-spec-and-commentary.pdf#page=165). Confirm current provisions before design. Dense groups do not meet the isolated tension spacing of 3 × 160 mm. Require developed reinforcement or concrete group checks including cracked-concrete breakout, pullout, pryout, splitting, edge distances and combined shear and tension.

[Exchange](Checks/Exchange.csv) tests one hypothetical end-transfer mechanism in the 6 m pier. The 1,800 archived heads give 0.671 for uniform full expected plate transfer. Assume uniform connector density n/H, slip stiffness k = 25, 100 or 400 kN/mm per head, and shear rigidities Ks and Kc of the steel and concrete strips. Use the earlier trial factors 0.5 and 0.7 on Ec = 33.541 GPa. With steel loaded at the top and concrete at the bottom, slip satisfies s″ = b²s, b² = (nk/H)(1/Ks + 1/Kc), s′(0) = −V/Kc and s′(H) = V/Ks. The closed form is an adaptation of [shear-lag mechanics, equations 2–3](https://pmc.ncbi.nlm.nih.gov/articles/PMC7559564/). Numerical quadrature checks total transfer to within 1e−8. The local peak is 2.08–8.14 times the mean. The first ideal shank limit occurs at 13.75–53.81 MN, below 75.141 MN under that upper test. Real anchorage forces require the actual distributed load path, calibrated slip and normal restraint. P36 concrete shear is not interface demand. [Cyclic tests by Zhao and Astaneh-Asl](https://ascelibrary.org/doi/10.1061/%28ASCE%290733-9445%282004%29130%3A2%28271%29) used a one-sided bolted panel. Their results do not certify the proposed two-sided detail.

## Reproduce

Use the repository root, original sibling outputs and fresh destinations. The first command reproduces Checks, including earlier cage sensitivities. The others produce Revised and Offset for D1800_R1600. Append --verify to either revised.py command with an existing table folder for readback verification. Each alternative is a separate numerical comparison. Never add their counts.

```
python -B ../outputs/Study39/Restraint/audit.py ../outputs/Study39/ReadbackA
python -B ../outputs/Study39/Restraint/revised.py ../outputs/Study39/ReadbackB
python -B ../outputs/Study39/Restraint/revised.py ../outputs/Study39/ReadbackC --offset
```
