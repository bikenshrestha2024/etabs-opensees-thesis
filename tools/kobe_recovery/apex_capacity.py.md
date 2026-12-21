# Inverted V connections at beam midspan

**All 40 model and joint combinations remain unverified.** The two dampers introduce a concentrated horizontal collector force and a reversing vertical action into the same beam. A trial reinforcement layout is available. There is no verified connection schedule for translating these actions into actual bar, concrete, plate or anchor forces.

## What the records show

The active [inverted V schedules](inverted_design.py.md) and [simultaneous connection actions](inverted_demands.py.md) give the following reduced-model screening results. C is per leg in kN·(s/m)^0.4. All three layouts use the same nominal coefficient from the Common study. Each maximum below comes from a separate search. Never combine the two maxima into a single load vector.

| Layout | C | Apices | Largest absolute H, kN | Largest absolute Z, kN | H divided by one face yield | H divided by both faces yield |
|---|---:|---:|---:|---:|---:|---:|
| M2 | 5200 | 10 | 3174.69 | 633.28 | 1.316 | 0.658 |
| M4 | 5200 | 10 | 2958.82 | 623.02 | 1.226 | 0.613 |
| M6 | 5200 | 20 | 3028.86 | 625.13 | 1.255 | 0.628 |

H follows global X or Y along the beam. Z is vertical, positive upwards. The forces act on the apex. Both components in each row below come from one recorded instant. The multiplier changes the damper coefficient only.

| Peak | Layout | Node / source beam | Storey and bay | Event and assignment | C multiplier | Time s | H kN | Z kN |
|---|---|---|---|---|---:|---:|---:|---:|
| H | M2 | 10305 / 403 | 13, 4-FG | Kocaeli YX | 1.15 | 8.385 | +3174.69 | -71.69 |
| H | M4 | 10305 / 403 | 13, 4-FG | Loma Prieta XY | 1.15 | 9.945 | -2958.82 | -14.88 |
| H | M6 | 12355 / 531 | 25, 4-FG | Hector Mine YX | 1.15 | 9.410 | -3028.86 | -49.92 |
| Z | M2 | 6482 / 295 | 13, C-45 | Kocaeli YX | 1.15 | 7.280 | -189.07 | -633.28 |
| Z | M4 | 4877 / 287 | 13, C-23 | Gorkha XY | 1.15 | 48.295 | +338.93 | +623.02 |
| Z | M6 | 4877 / 287 | 13, C-23 | Northridge XY | 1.15 | 5.080 | -214.97 | -625.13 |

40 of 40 individual horizontal envelopes exceed the nominal yield of six trial bars. Sharing the full horizontal force equally across twelve bars reduces every ratio below unity. This difference makes load distribution and anchorage critical. Neither comparison establishes which bars carry the load or whether any bar yields. The device sizing reserve has no direct counterpart in the recorded joint histories. Check qualified device upper bounds separately.

## Inputs and calculations

The [reader](apex_capacity.py) checks the active selection, receipt digests and geometry. It associates each physical upper node with one continuous, unreleased 600 × 800 mm source beam along the bay axis and checks the node at station 3 m of 6 m. Member connectivity alone cannot verify a connection detail. Each node must have both extrema for eight earthquakes, two axis assignments and three coefficient multipliers (0.85, 1, 1.15). This gives 96 records per node and 3,840 records overall. The records contain sampled extrema. They can miss intersample peaks and the governing interaction at other times.

The source is the matching serialized model and its `Research_Material_Assignment_V161.json` card, section `RC_BEAM_600x800_FIBER`. M2 and M4 use the matching base frame card from the fitted Kobe XY verification directory. M6 uses the inverted domain under NodePhases. The script checks the base model fingerprint separately from the device schedule. The cards report no approval and an empty reinforcement evidence field. The [section constructor](../../components/sections/definitions.py) uses six bars across y and two across z, including corners once. The fallback count of four does not apply. Trial properties include 32 mm longitudinal bars with nominal yield 500 MPa, 40 mm cover and 12 mm hoops at 100 mm with two horizontal and six vertical legs. The modeled cover and core strengths are 34.47 and 40.11 MPa. Treat these as beam model inputs only. A wall cube grade does not supply beam test data.

* One face has area `6 π (32 mm)² / 4 = 4825.49 mm²`. Under full development the nominal steel yield force is `As fy / 1000 = 2412.74 kN`, with 1 MPa equal to 1 N/mm². The two-face reference is twice that value. The field `required_tie_mm2` is `1000 |H| / fy`, the idealized area at yield. No resistance factor, pre-existing stress or strain hardening is included.
* The horizontal sensitivity assigns the entire action to longitudinal tension on one side of the connection. Actual force may split between tension, compression and the diaphragm. An eccentric plate can increase local bar forces. These two area assumptions do not bound joint capacity.
* For scale only, equilibrium of a simply supported 6 m span under a central vertical point load gives `|Z| / 2` kN per support and `|Z| × 6 / 4` kN·m at midspan. The real beam remains continuous. No releases were added. Use concurrent member forces for its design.

## Evidence still required

1. Establish the actual beam cage, steel grade and bar continuity from drawings and test records. Check development and splices on both sides of each reversing tie. Establish the compression strut, confinement, bearing area, transverse splitting reinforcement and nodal capacity.
2. Obtain pin and clevis details, gusset thickness, stiffeners, welds, bolts, plate eccentricity, anchor type, spacing, edge distances and embedment. Check cyclic tension and shear interaction, breakout, pullout, pryout, steel failure and out-of-plane stability including the two individual leg forces. Their resultant alone cannot size each pin.
3. Use qualified device forces and simultaneous gravity, diaphragm, slab, frame and device actions for axial, bending, shear and torsion checks. Verify that the load reaches the lateral system and supports. Keep the full gravity benchmark separate from seismic mass. Repeat the check on validated nonlinear histories with the applicable project load combinations.

## Sources and scope

* Aaron B. Colorito, Kenneth E. Wilson, Oguzhan Bayrak and Francesco M. Russo (2017), *Strut-and-Tie Modeling (STM) for Concrete Structures, Design Examples*, FHWA-NHI-17-071. [Example 1, Step 7, p. 1-13, PDF p. 37](https://www.fhwa.dot.gov/bridge/concrete/nhi17071.pdf#page=37) reproduces AASHTO LRFD Eq. 5.8.2.4.1-1. Setting prestressing area to zero gives the nominal tie yield reference used here. [Step 10, Fig. 1-20, PDF p. 56](https://www.fhwa.dot.gov/bridge/concrete/nhi17071.pdf#page=56) explains development beyond the extended nodal zone. These bridge examples supply mechanics only.
* FEMA, *NEHRP Recommended Seismic Provisions, Design Examples*, P-1051, [chapter 16, discussion of Figs. 16.5-7 and 16.5-8, PDF p. 876](https://www.wbdg.org/FFC/DHS/fema_p_1051_design_examples_2015.pdf#page=876). Separate checks for the collector, diaphragm, gussets, supports and connection load path remain necessary after sizing the damper system.
* [Nepal Department of Urban Development and Building Construction, NBC 105:2025](https://dudbc.gov.np/pages/building-code/) provides the project seismic basis. No foreign resistance factor or connection approval is transferred to the project. The trial cage and multipliers come from the project records.

## Reproduction

Run from the private One_Metre directory with the checkout on PYTHONPATH. The command prints per-node JSON without changing the solver, schedule or output files.

```powershell
foreach ($layout in 'M2','M4','M6') {
    python -B -m tools.kobe_recovery.apex_capacity . $layout
}
```

An explicit `--study` accepts the study root or its model directory. The selection must match the active schedule. Run the [tests](../../tests/test_apex_capacity.py) with `M6_INVERTED_HOME` pointing to One_Metre to include the three private models.
