# Product check for the 4.00 m storey study

**Retain the four solved files as a sensitivity study. Do not order hardware from these results.** The mass of a fabricated receiver has to come from its full assembly. No matching supplier part number, approved shop assembly, mass certificate or cyclic qualification was found in the project material reviewed.

[Proposed parts and masses](ReceiverLedger.csv) · [Bearing and connection catalogues](../Ends/ReceiverManuals.md) · [Stud comparison](../Plate/StudManuals.md) · [Plate sizes](PlateCuts.csv) · [Taylor comparison](Taylor.csv)

## 1   What contributes to the M5 weight

The model has 112 conventional legs, 56 paired heads, 36 shared column sleeves and 20 wall posts. It has no FVDs. The independent calculation in [products.py](products.py) matches the nodal assignments in all four layouts. The quantities below are weights in kN. Dividing by 9.81 gives the equivalent mass in tonnes.

| Origin | M5 weight | Evidence |
|---|---:|---|
| Boxes and shared heads | 9,943.41 | Rectangular hollow volumes using the proposed outer and inner dimensions |
| Sleeves | 4,634.74 | 70 and 150 mm radial thicknesses. The upper section needs its own fabrication route |
| Diaphragms, posts and local returns | 2,320.66 | Includes concrete deductions at diaphragms and local returns. Holes and overlaps still need takeoff |
| Keys inside the heel budget | 2,149.28 | Two rectangular blocks and four round pins per leg, subject to detailing |
| Heel fittings after allocating keys | 2,890.72 | Residual allowance, no verified product mass |
| Apex fittings | 4,480.00 | 80 kN per shared head, no verified product mass |
| **Total** | **26,418.80** | **2,693.05 t equivalent** |

Key volumes include material at pin bores. The remaining budget is unallocated. Preliminary diaphragm cutouts could remove 118–176 kN and local return solids could overlap by 3.04 kN in M5. These potential deductions are not credited. See [part checks](../Ends/WeightAudit.csv).

The first three lines total 16,898.80 kN before rounding. The fitting budget is 9,520 kN, of which the key geometry already uses 2,149.28 kN. The remaining **7,370.72 kN** represents 27.90% of the total. Removing it would still leave 19,048.08 kN. That subtraction gives a bookkeeping sensitivity, not a viable lighter design. A 300 × 1,500 mm box with a 170 × 1,320 mm void and a length of 4,400 mm accounts for 76.44 kN per leg. Confirm the box sections before refining small fittings. No hardware weight has been zeroed.

The analytical CHS extends 5 m between work points. The proposed joint assembly leaves only 445–479 mm of free tube. A shorter shaft deduction alone would omit end steel, eccentricity, flexible components and changes in buckling length. The steel transfer route is absent from the direct RC model. Use one complete physical load path per scenario. See [geometry and interaction](../Ends/README.md).

## 2   P36 plate supply and continuations

The vertical P36 web is modelled centrally inside the 600 mm wall. Net concrete is 564 mm. The calculation assumes density 7,850 kg/m³ and specified yield 345 MPa. A candidate specification is ASTM A572/A572M Grade 50 [345], Type 1, 2 or 3. [AISC 341-22](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=58), Tables A3.1(c) and A3.2, plate row, gives a 100 mm limit for this route and factors Ry = 1.1, Rt = 1.2. A 150 mm solid sleeve wall, 400 mm diaphragm block and solid posts do not inherit that product basis. Material, fabrication and allowable thickness need separate specification for those parts. The thickness limit applies to a single plate in that route. Built-up construction needs explicit weld and lamellar-tearing checks.

| Modelled region per level | Count over 25 storeys | Gross steel mass each | Stock implication |
|---|---:|---:|---|
| 2,000 × 4,000 × 36 mm | 100 | 2,260.8 kg | Inside both dimension ranges |
| 4,000 × 4,000 × 36 mm | 50 | 4,521.6 kg | Wide mill or engineered seam |
| 6,000 × 4,000 × 36 mm | 75 | 6,782.4 kg | Wide mill or engineered seam |

These are full-height regions expressed as rectangular blanks. The fabrication split, holes, intersections, floor splices and edge steel remain open. [SSAB Grade 50 mill plate](https://www.ssab.com/en-us/brands-and-products/commercial-steel/structural-steel/astm-a572/grade-50), dimension range, lists a standard maximum width of 3,350 mm. [Jindal Steel plate range](https://www.jindalsteel.in/our-portfolio/plates) lists trimmed widths to 4,900 mm and lengths to 24 m. Its [construction grades table, p. 18](https://docs.jindalsteel.in/document/124/1767784008_PlatesBrochure_digital.pdf#page=18) includes A572 Gr. 50 up to 100 mm. Ask for written confirmation of 4,000 mm trimmed width at 36 mm in the specified type, regional delivery, weldability, dimensional tolerances, traceability and toughness. A range alone cannot establish availability of a combination.

Shell geometry gives 3,400 m² per model. The steel contributes 9,425.84 kN gross and 6,366.74 kN after displaced concrete. The stud schedule covers 2,800 m² of lower X and full Y zones. The remaining 600 m² comprises 1,500 mm-high X regions **beside** the coupling beams. Their plate weight is present. The stud grid does not provide independent rows in them. Check the boundary path there and at openings before crediting restraint.

[AISC 341-22 §§H6.1–H6.6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) allows concrete on both sides of a web. The selected 282/36/282 arrangement is a project choice. Establish HBE and VBE continuity, their connection and restraint, web stability and transfer around each opening before claiming that the hybrid wall qualifies. At the assumed grade the web-only nominal line shear is 7.452 kN/mm. The expected line shear is 8.1972 kN/mm. H6.3b also considers the active concrete contribution. H6.6c addresses development of nominal plate shear along edges. H6.6d separates local tension and collective shear using the smaller expected steel or RC-panel strength. The 3.683 local full-steel probe is a stress sensitivity, not by itself the prescribed collective check. Each new seam and each storey transition needs a defined force path, weld preparation, access, inspection and protected bar corridors. A diaphragm constraint does not provide these.

## 3   Headed studs, bearing and guides

The assumed Ø19 stud has a 150 mm straight shank and 10 mm head. In the [KÖCO data sheet, p. 2](https://koeco.net/media/pages/produkte/kopfbolzen-sd/3e75cb8615-1725532144/datasheet_shear_connectors_sd_en.pdf#page=2) the listed 150 mm and 175 mm sizes are overall installed lengths. Under the half-shank effective contact assumption the original 0.996 becomes 1.067 and 0.905 respectively. These are bearing proxies for the existing forces. At the same count the net weight changes by −21.23 and +67.10 kN. The proposed pitches of 76 and 80 mm are below 100 mm in [ETA-03/0039, Annex B, Table 4](https://koeco.net/media/pages/unternehmen/zertifikate/5a45ed317a-1732017536/eta-03-0039-8.06.01-337-14-e.pdf#page=10). The assessment covers static and quasi-static loading. Rework spacing, head clearances, welding, tension, concrete breakout, group action, cyclic slip and local plate buckling as one detail.

The [receiver comparison](../Ends/ReceiverManuals.md) checks CHS casting scope, fork and pin dimensions, moving and static bearing ratings, guide friction and welding consumables. No listed part is a verified match. CAST CONNEX documents a custom 406 mm [TD Terrace splice](https://www.castconnex.com/projects/td-terrace). This is a tube splice. No seismic rating or installed weight for our receiver follows from this example. The guide coefficients reviewed exclude seismic use. Price and weigh the complete pin, eye, seat, liner, bush, guides, stops, keeper plates, bolts, welds, local reinforcement and support steel against one drawing revision. Use the tested force–slip and friction data with offsets in the global model before relying on a bypass. Across the three braced layouts there are 64 column stations and 40 wall legs. The 250 ordinary beam ends at walls and the 200 coupling-beam jambs in a typical schedule are separate interfaces. Each needs coordinated reinforcement and development details.

## 4   Taylor connections in the future damped layouts

The supplied Taylor Devices *Gusset-to-Gusset Assembly Guide*, Imperial 7.25, pp. 2–6, covers integral and HSS extenders, pins, bearings, tang plates and double gussets. The engineer of record is responsible for the gusset. The guide includes options with different supplier responsibilities. For example, p. 5 shows a 6.03 in bore in the welded tang option for 17200. This is different from the nominal bearing bore. The construction tolerances, weld, material and geometry of the complete option must travel together. [Taylor catalogue and assembly guide](https://www.taylordevices.com/resources/brochures-and-catalogs/).

[Metric dimensions](https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions_Metric.pdf) and [US dimensions](https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions.pdf), Rev 2-2025, page 1, identify model 17200 at 6,500 kN and 1,350 kip respectively. The latter converts to about 6,005 kN. The metric standard clevis–clevis row gives 2,134 mm mid-stroke length, ±125 mm stroke, 152 mm bore and 1,814 kg. These are examples for comparison. The listed weight does not cover a separate custom receiver. Page 2 bases flange details on a 6.1 m reference pin distance. A 5 m bay needs a matching drawing. Do not interpret Cd = 5,200 kN(s/m)^0.4 as a device force rating. Obtain a consistent model, end option, velocity–force envelope, maximum stroke, temperature range, cyclic qualification, tolerances and part-by-part installed mass. The four current layouts have no FVD.

## 5   Release data

Use [Supplier return](SupplierReturn.csv) to collect drawing references and net installed weights before changing results. Retain opening coordinates and the latest section sizes. Replace existing allowances once at their assembly IDs. Recalculate eccentricity and first moments, refit stiffness and restraint, and rerun gravity, P–Delta and both linear seismic methods before any earthquake histories.
