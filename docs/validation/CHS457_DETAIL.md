# CHS457 · What can change at the same recorded demand?

[Baseline and numerical checks](CHS457.md) · [Data](../../REPORTS/STUDIES/CHS457/) · [Brace product and transition](CHS457_BRACE.md) · [Plate and anchors](CHS457_PLATE.md) · [Coupling beam cages](CHS457_COUPLING.md) · [Motion and damping review](../../VIVA/15_MOTIONS.md) · [13-file source ledger](../../LITERATURE/CHS457_DETAIL_EVIDENCE.csv)

**Decision. Keep the alternative details in the research comparison.** The bar schedules remove the original ordinary-beam and coupling area exceedances on the archived forces. They do not close the six gross wall checks, the end connection, local pier or composite transfer checks. This update did not alter Claude's nonlinear model. For the next iteration, qualify the steel product and end connection together and resolve transfer at storey 13 before changing the nonlinear reference.

## One beam schedule for every layout

Each layout has 3,300 ordinary beam segments, 750 physical beam identifiers, 1,786 design zones and 450 columns. The [reader](../../components/nbc105/chs457_frame.py) checks the signed action receipts, reference schedule hashes, identical geometry and common bar layouts. It first reproduces the published beam maxima within 10⁻⁹. It then stacks 38 actions per layout, keeping both gravity cases, 16 ULS and eight SLS ESM cases, plus six scaled MRSM bounds for each state. The eight initial IS stability cases remain separate. See [the baseline](CHS457.md) for load, sign and spectrum limitations. The force envelopes do not include a new independent 25% frame design or an Annex B adjacency amplification.

| Screen | Old rows > 1 | Proposed rows > 1 | Largest proposed index |
|---|---:|---:|---:|
| ESM ULS ordinary beams | 286 | 0 | 0.999834 |
| ESM SLS ordinary beams | 156 | 0 | 0.999989 |
| MRSM ULS ordinary beams | 0 | 0 | 0.903472 |
| MRSM SLS ordinary beams | 0 | 0 | 0.964323 |
| ESM ULS coupling diagonal steel | 6 | 0 | 0.995119 |
| MRSM ULS coupling diagonal steel | 0 | 0 | 0.987357 |

These are force-to-strength screens. SLS cracking, deflection and vibration need their own limits. The margin at the most highly used zones is very small. See the [42 frame summaries](../../REPORTS/STUDIES/CHS457/Frame/Summary.csv), [442 prior exceedances](../../REPORTS/STUDIES/CHS457/Frame/Flags.csv), [common bar schedule](../../REPORTS/STUDIES/CHS457/Frame/Schedule.csv) and [coupling checks](../../REPORTS/STUDIES/CHS457/Coupling/Summary.csv). An action count is not a count of distinct members.

### Flexure, shear and joint transfer

The 480 × 1000 mm beams retain M45 and Fe500. The search keeps at least the original top and bottom areas and fits the project's discrete one- or two-layer menu. It checks both bending signs with axial load and the torsional equivalent moment. At the supports it enforces the bottom-to-top area requirement and at intermediate sections it checks the quarter-area minimum against the larger end. An altered diameter or number of layers is a new detail even if the area is similar. See [NBC 105:2025](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf), Annex A §4.1.2, printed pp. 60–61, and IS 456:2000 §§26.3.2, 38 and 41.

The current proposal changes longitudinal bars at 234 common zones and transverse links at 36, including two with both changes. The capacity shear update keeps the reference gravity part and does not reduce the old shear or pull floor. It applies 1.4 times the greater opposing end capacity sum divided by clear span and includes the measured shear and torque envelope. This keeps the previous brace-pull floor as a precaution. It cannot qualify a new CHS gusset, simultaneous postbuckling pull or its collector. See Annex A §4.1.3, pp. 62–64, IS 456 §§40–41 and [the separate connection demand](CHS457_BRACE.md).

At fixed longitudinal column cages, the peak [column](../../REPORTS/STUDIES/CHS457/Frame/Columns.csv) index is 0.615. The [900 directional joint rows](../../REPORTS/STUDIES/CHS457/Frame/Joints.csv) meet the implemented nominal shear screen. The lowest nonroof column-to-beam moment ratio is 2.032 versus the strict 1.2 threshold. The roof exception applies to 36 directional moment checks. It gives no anchorage or confinement exemption. See §§4.2–4.4, pp. 64–74. Final hoop routing, cyclic degradation and joint confinement are outside the capacity screen.

### Exterior development and mass

The [550 projection trials](../../REPORTS/STUDIES/CHS457/Frame/Ends.csv) use the existing exterior-hook routine. For both faces the code review uses fy db/(4.85 √fck), extends to at least the column depth less cover in the project interpretation of §4.4.2(b), and includes a 12db return. Compare the printed Eq. 4.4.2 and Figs. 4-11 and 4-12, pp. 72–73, directly. The 36db straight development rule from Table 4.3 on p. 74 is a separate check. The confined stub envelope assumes an 8db internal mandrel, separate side-by-side layers and 25 mm extension increments. Passing projection and depth checks does not verify three-dimensional bend clearance or confinement.

The 200–325 mm stub envelopes are **optional**. Building every one as new solid concrete would add a gross 1,705.2 kN before overlap corrections. The diagonal change also alters steel volume. No extra mass or stiffness is silently assigned. Update the actual concrete volumes, steel, clearances, gravity, mass, periods and seismic cases if a revised geometry is adopted.

## Storey 13 wall shear

The [six Y-direction cuts](../../REPORTS/STUDIES/CHS457/Frame/Walls.csv) are 6 m long at elevations 45.6–49.4 m. The present rectangular screen uses d = 0.8L, b = 600 mm and 0.62 √45 = 4.1591 MPa under Annex A §5.2, Eqs. 5.2.1–5.2.4, p. 77. The maximum M3 stress is 4.562 MPa. More horizontal bars by themselves cannot remove a maximum-stress exceedance.

| Comparison at fixed shear | M3 | M5 |
|---|---:|---:|
| Gross width rounded up to 25 mm | 675 mm | 625 mm |
| Gross concrete strength rounded up to 5 MPa | 55 MPa | 50 MPa |
| Minimum shear transfer away from a 572 mm net web, largest cut | 1,719 kN | 936 kN |

The first two rows are independent lower-bound sensitivities at the old demand. They are not approved section changes or a check of material availability. The centroid of a 1,200 mm end zone gives a trial 5,400 mm effective depth. The actual tension resultant must be established before crediting it. Even this trial leaves a maximum index of 1.023 if only the 572 mm concrete web takes all shear. Retain the original gross flags. The bonded concrete share is conditional on interface behaviour. A stud steel check alone cannot validate the division of force. The separate IS shear and 700 local pier proportions remain on the [baseline register](CHS457.md).

## Revit and reproduction

Open **P28 · Whole building → Detail trials** or use either Studio's CHS 457 panel. In **Revit IFC** link the selected layout, then link `Trial_ends_and_base.ifc` once at the same origin. The overlay is shared by the seven matched layouts. It contains 550 beam-end projections, nine plate extensions and 7,776 modelled stud stems with heads grouped into 18 face objects. Y plates terminate at the X faces in this coordination view. Connection welds, transfer hardware, foundation concrete, heads above the foundation and bent bars are excluded. The overlay cannot determine actual raft fit or clear a clash check.

After the [baseline replay](CHS457.md), run the following in the repository with the project Conda interpreter. Use the archived section and case hashes. The detail modules reuse verified responses. They do not start a building history.

```python
from pathlib import Path
from components.nbc105 import chs457_frame, chs457_plate, chs457_brace
from components.nbc105 import chs457_coupling, chs457_report
from components.ui import chs457_detail_ifc

study = Path("../outputs/CHS457").resolve()
source = study.with_name("Common480_SHS350x16_R84x15_P28")
chs457_frame.build(source, study, study / "Frame")
chs457_brace.build(study, study / "Brace")
chs457_plate.build(study, study / "Plate")
chs457_coupling.build(study, study / "Coupling")
chs457_detail_ifc.build(study)
chs457_report.publish(study)
```

The [common ledger](../../LITERATURE/CHS457_DETAIL_EVIDENCE.csv) distinguishes exact duplicate uploads, a different cover and the Lepage conference paper from the later journal paper. The research chapters explain the specific equations and specimen limits used. No measurement from a different specimen changed the active history solver.

[Paired M45 and net M60 reruns](CHS457_RECHECK.md) preserve these results and compare new wall actions, exterior bar positions, one-pin joints and foundation depth trials.
