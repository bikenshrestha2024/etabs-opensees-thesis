# P36 and coupling beams at 4.000 m floor to floor

**Research hold.** The ordinary 800 × 1,050 mm beam leaves 2,950 mm below it. The 600 × 1,500 mm coupling beam over a 2,000 mm wide opening leaves 2,500 mm. Each 600 mm plated web has 282 mm concrete on each side of a central 36 mm vertical plate. The calculations assume M45 and Fe550. They retain the original in-plan opening locations. The structural response must come from the new geometry and mass.

## Mass and fit

* The 150 X panels use 2,500 mm below each coupling beam and the 75 Y panels use 4,000 mm. The two stud faces reserve space for the original and R96 diagonal bars. Stud centres are omitted wherever either scheme needs the head radius of 16 mm plus 25 mm working clearance. The 1,500 mm X bands next to headers have no independent stud rows. [GridAudit](GridAudit.csv) retains all masks and spacing checks.
* There are 239,320 studs with 19 × 150 mm shanks and 32 × 10 mm heads. At 7,850 kg/m³ for steel and 24.992618 kN/m³ for displaced concrete, the net addition per model is 629.539910 kN. [Mass](Mass.csv) deducts 30,834.01 kg from 95,007.30 kg of steel. [ShellMass](ShellMass.csv) assigns each stud once. [NodeMass](NodeMass.csv) distributes the weight to plate mid-surface nodes by bilinear interpolation, checking force, height moment and along-wall moment. Small face-normal offsets are tabulated but omitted from the nodal eccentricity. Collars and weld allowances are excluded.
* [Seats](Seats.csv) has 200 seats per schedule. The minimum projected head clearance is 25.486 mm. The check does not establish three-dimensional constructibility. A 1,942 mm anchorage seat accommodates the assumed individually staggered ends by as little as 1.99 mm. All 200 square-ended arrangements exceed that seat. The minimum nominal hook gap is 0.45 mm. An assumed 40-bar-diameter development length for Fe550 needs confirmation.
* R96 changes the two lower diagonal groups on levels 3–5 to ten 36 mm bars **per diagonal** at 27.1°, pitch 72 mm, with Ø10 overlapping links at 32 mm. The roof retains ten 32 mm bars per diagonal with angle increased to 9.6°. Other levels use the original schedule. New strength and force sharing require the current action archive. Link calculations use Fe550 for confinement. The 415 MPa sensitivity is separate.

## Transfer and stability

[ANSI/AISC 341-22 §§H6.3, H6.5 and H6.6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181) distinguish boundary transfer, panel stability, local buckling restraint and collective anchor shear. For collective shear, the lesser expected shear strength of the reinforced panel and steel plate governs. The full expected steel comparison below is an upper sensitivity pending a verified expected concrete contribution. Assumed stud resistance and bearing limits are conditional.

* [Transfer](Transfer.csv) uses signed row equilibrium of parallel steel and concrete strips, 0.5 and 0.7 concrete stiffness multipliers and 25, 100 and 400 kN/mm tangential stiffness per stud. Under full expected steel transfer, the largest group shear ratio is 0.571. Local elastic concentration reaches 3.683. With projected bearing at 20.25 MPa, 142 of 225 panels lack group equilibrium at 75 mm effective contact, versus none at 112.5 mm. [Slip](Slip.csv) assumes ideal monotonic redistribution. The numbers do not establish cyclic slip resistance or concrete breakout strength.
* [Stud product audit](StudManuals.md) distinguishes the 608 mm centre-spacing limit under AISC 360-22 §I8.3e from a separate boundary-band screen. Interior horizontal gaps reach 1,200 mm and flag 82 X panels. Vertical end bands reach 794 mm, with 150 X panels flagged by the combined screen. The height of the plate and the distribution of the reserved zones still require a verified load path.
* [Panel](Panel.csv) compares simply supported elastic buckling with 8 and 14 sine terms per direction. At 14 terms the peak nominal shear ratio is 2.000 for the bare plate and 0.390 with 1 kN/mm ideal bilateral restraint per stud. The assumed normal stiffness is uncalibrated. [UpperBand](UpperBand.csv) additionally extends each X panel through the header elevation without new studs. The respective X-only peaks are 1.516 and 0.598. [Edges](Edges.csv) checks an idealized symmetric end reaction and an integral 36 mm return. It does not establish a usable boundary or continuous weld detail.

## Interaction at the current storey height

[Sources](Sources.csv) identifies 49 signed cases for each configuration, including both signs for the paired combinations. [Headers](Headers.csv) and [Piers](Piers.csv) check the two ends of each member against matched case data. The peak values below can occur in different cases. [Contact](Contact.csv) applies the pier shear to the idealized transfer strip as a sensitivity. It does not measure connector force in the global model.

| Layout | Original coupling beams over 1 of 100 | Original peak | R96 peak | P36 web shear index | Shank index | 75 mm bearing index |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M0 | 0 | 0.92689 | 0.91300 | 0.14969 | 0.42601 | 0.91826 |
| M1 | 0 | 0.97770 | 0.96288 | 0.15233 | 0.43353 | 0.93446 |
| M3 | 8 | 1.01093 | 0.99554 | 0.15602 | 0.44468 | 0.95850 |
| M5 | 12 | 1.01422 | 0.99885 | 0.16234 | 0.46202 | 0.99587 |

The M5 second-storey Y pier at Y6 between X6 and X12 governs the contact sensitivity. At 6,532.76 kN bottom shear, 28.737 kN peak shank demand requires 74.69 mm effective bearing. Assuming 112.5 mm instead gives 0.66391. The expected-strength check above remains open. [HeightComparison](HeightComparison.csv) shows M5 peak 75 mm bearing changing from 1.01253 to 0.99587 and M3 original coupling exceedances rising from four to eight. The old cases have 3.80 m storeys and 1,000 mm beam depth. The current cases have 4.00 m storeys and 1,050 mm depth. Geometry, equipment mass and actions changed together.

### Common opening reinforcement and construction sensitivity

* [Anchorage](Anchorage.csv) contains two schedules for the same 200 opening ends. Count the ends once. On levels 11–17, 56 ends need more than the present 16Ø28 per face. [HorizontalOptions](HorizontalOptions.csv) checks a uniform 17Ø28 per face in each 1,500 mm header, providing 10,468 mm² against 10,053 mm² maximum, index 0.96038. The 85.5 mm pitch gives 57.5 mm clear with 40 mm cover and 12 mm link allowance. A comparison with 18Ø28 gives 0.90703 and 52.47 mm clear. This checks area and row spacing only.
* The provisional 400 mm outside end zone reaches 4.874% required steel on gross width at L1. [VerticalOptions](VerticalOptions.csv) separately uses 564 mm net concrete for a 4% working target, with the higher 4.4% target shown separately. [JambScreen](JambScreen.csv) sorts by smallest tested zone then minimum provided area, requiring projected clear spacing of at least one diameter or 25 mm, whichever is larger, and at least 25 mm to the first stud head. Only four outside ends on each of L1 and L2 require widening in this screen. Total bars across both faces are 12Ø36 in 550 mm on L1 (3.938% net) and 8Ø40 in 450 mm on L2 (3.961%). An alternative 10Ø36 in 500 mm on L2 (3.609%, 54 mm clear) retains the L1 diameter. The alternatives leave all opening edges fixed.
* Widening a confinement zone moves bar centroids. Replacement by equal area does not verify axial–moment resistance, confinement, splice locations or continuity. At all 200 ends the projected strip would be short by 5–31 mm if the selected vertical row, Ø28 horizontal row, 12 mm link and 40 mm cover coincide at the diagonal cage. This is a congestion warning. It requires three-dimensional routing and development checks. The 1,120 mm horizontal extension is a 40-diameter assumption. No changes to as-modelled mass, stiffness or original reinforcement are implied by these local alternatives.
* [AngleOptions](AngleOptions.csv) recomputes paired axial, shear and moment bounds at both ends and rechecks projected stud, cover and staggered-seat clearances at 11 slope offsets. The M5 level 4 coupling beam on X6, span 14–16, has only 0.04087° or 0.900 mm half-span rise reserve. At 27.05° the maximum level 3–5 index is 1.00026. At 27.15° the projected minimum head gap is 24.82 mm against the assumed 25 mm allowance. A 0.1° reduction puts four M5 members above unity. The nominal R96 screen cannot establish a buildable tolerance. A change to diagonal bars, stud positions or wall end zones needs updated section, connection and load checks before nonlinear runs.

## Reproduction

From the repository root run each command with the project environment and assertions enabled. The sibling Level800 archive supplies the original node numbering, wall detail geometry and strip and panel kernels. The transformation in mass.py uses the old 3,800/2,300 mm coordinates only to locate the original mesh points and sends them to 4,000/2,500 mm. The action reader rejects inconsistent floor elevations and model hashes.

```text
python -B ../outputs/Beam800x1050_Storey4000/Plate/mass.py
python -B ../outputs/Beam800x1050_Storey4000/Plate/plate_check.py
python -B ../outputs/Beam800x1050_Storey4000/Plate/upper_band.py
python -B ../outputs/Beam800x1050_Storey4000/Plate/demand.py --models
python -B ../outputs/Beam800x1050_Storey4000/Plate/demand.py
python -B ../outputs/Beam800x1050_Storey4000/Plate/demand.py --jambs
python -B ../outputs/Beam800x1050_Storey4000/Plate/jamb_options.py
python -B ../outputs/Beam800x1050_Storey4000/Plate/stud_manual.py
python -B ../outputs/Beam800x1050_Storey4000/Plate/height_comparison.py
python -B ../outputs/Beam800x1050_Storey4000/Plate/verify_plate.py --actions
```

The three demand commands require the new models, 49 signed case files per layout, and Build/PierSizing.csv respectively. The [NBC 105:2025 Annex A §§5.5–5.6 and Fig. 5-1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102) basis is extended in the project to include axial force and max(V, 2M/L) at each paired case and end. Absolute gravity and seismic component bounds do not imply simultaneous peaks. Opening reinforcement retains interrupted vertical steel across 2,000 mm and horizontal steel across 2,500 mm. The horizontal check combines replacement and ordinary steel in a common header without a reduction for straight axial bars. Anchor development, confinement, local short-pier classification, field tolerances and interaction with the P36 boundaries remain open.
