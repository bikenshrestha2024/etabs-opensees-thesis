# Beam width study for M0–M6

[Open the comparison](index.html) · [Word](../../../REPORTS/STUDIES/P36_WIDTH/ALL_LAYOUTS/UNIFORM/20261227_WIDTH_REVIEW/WidthReview.docx) · [PDF](../../../REPORTS/STUDIES/P36_WIDTH/ALL_LAYOUTS/UNIFORM/20261227_WIDTH_REVIEW/WidthReview.pdf) · [750 workbook](../../../REPORTS/STUDIES/P36_WIDTH/ALL_LAYOUTS/UNIFORM/20261227_WIDTH_REVIEW/Level750.xlsx) · [800 workbook](../../../REPORTS/STUDIES/P36_WIDTH/ALL_LAYOUTS/UNIFORM/20261227_WIDTH_REVIEW/Level800.xlsx)

**Research hold, 27 December 2026.** Level800/U800 is the reference and Level750/U750 is the requested comparison. Both have unresolved strength and connection checks. Do not proceed to the eight bidirectional peak checks or the full Northridge history. No earthquake histories from previous building versions are used as evidence. Floor openings stay fixed. Foundation design is excluded.

## First read the revised RC schedule

[Whole building and assumptions](System.md) · [Earlier 600 × 800 model](History.md) · [RC calculations and reinforcement](../../../REPORTS/STUDIES/P36_WIDTH/ALL_LAYOUTS/UNIFORM/20261227_WIDTH_REVIEW/System.xlsx) · [Revised coupling arrangement](CBReview.md)

The 800 × 1,000 mm candidate with 65 mm crossing offset clears the direct frame and support-specific checks. The 750 mm alternative has 56 shear flags on the comparable RC screen. The alternative placement of the larger reaction still exceeds selected links in 20 U800 zones. Retain separate amplified checks. Neither schedule qualifies the building for nonlinear runs.

## Original amplified comparison

Both series use 1,000 mm deep ordinary beams, 1,300 mm square columns, M45 concrete, Fe550 reinforcement, 140 mm ShellDKGQ floors, explicit 600 × 1,500 mm coupling beams and 600 mm walls. The plated zones consist of 282 mm concrete, one 36 mm central vertical steel plate and 282 mm concrete. CHS braces are 406.4 × 20 mm without ribs. M0 to M6 have 0, 20, 0, 56, 36, 112 and 72 active CHS members and 0, 0, 20, 0, 20, 0 and 40 inactive damper legs respectively. Host weight is included. No device performance follows from a linear check with inactive dampers.

| Check | 750 × 1,000 | 800 × 1,000 |
|---|---:|---:|
| Beam zones over the local shear limit | 84 / 1,786 | 20 / 1,786 |
| Distinct affected spans | 46 / 750 | 14 / 750 |
| Floor 12 / floor 13 / roof zones | 20 / 44 / 20 | 20 / 0 / 0 |
| Alternative using the larger reaction at both ends | 100 / 1,786 | 28 / 1,786 |
| Peak local shear stress against 4 MPa | 4.5004 | 4.2922 |
| Static stability flags in floor 12 columns | 10 / 18 | 10 / 18 |
| Maximum column interaction under MRSM | 0.7570 | 0.7670 |
| Coupling diagonal flags across layout instances | 16 / 700 | 16 / 700 |
| Receiver gravity bearing using net area at 30 MPa | 20 / 128 | 20 / 128 |
| P36 bearing sensitivity at half contact | 4 / 1,575 | 4 / 1,575 |

The two beam checks use the same zones. Do not add them. [BeamDrivers](BeamDrivers.csv) identifies the governing shear rule, analyzed force and independent torque source, including signed case, segment and cut. The largest shear and torque need not be concurrent. A governing capacity shear or pull is a design action rather than a recorded elastic shear.

* At floor 12 both widths flag the same 14 spans. At beam 342 END the narrower option has 2,591.39 kN of capacity shear before reserve, 38.81 kNm of torque and 830.67 mm of effective depth. The 65 mm layer shift affects available depth. The required effective depth is 934.58 mm for this selected reinforcement. The lower bound in [CriticalDepth](Level750/Frame/CriticalDepth.csv) permits reselection of bars.
* At floor 13 the lower bound already exceeds 1,000 mm at 379 START, 387 END, 395 START and 403 END. For 403, the 1.05 factor times 2,703.43 kN plus 1.6 times 75.97 kNm divided by 0.750 m gives 3,000.67 kN. At 4 MPa over 750 mm, this needs 1,000.22 mm versus 943 mm provided. More links cannot restore the section stress margin.
* [ColumnSummary](ColumnSummary.csv) separates load families. The ten flags are M5 (six) and M6 (four) under Y static stability with 2.75 adjacent-member amplification. The governing interaction is 1.2678 for column 230 in U750 and 1.2895 for column 110 in U800. Gravity, MRSM and the 25% isolated-frame column checks have no such flags. ULS static actions remain in the project envelope as a sensitivity. They do not establish a failed MRSM result. The global combinations are first order, with P–Δ drift and isolated-frame checks reported separately.
* The prescribed 1,300 mm cage peaks at 3.9945%. The trial at 4.3484% is above the design limit. At fixed force, 1,350 mm with 48Ø40 + 12Ø36 has peak interaction 0.9637 and 0.9768. The first complete beam menus with 1,300 columns at 25 mm steps use depths 1,125 and 1,075 mm respectively. The two alternative sections have different loads, stiffness, detailing and connection clearances. Rebuild and rerun before any adoption.

## How the load reaches the frame

Narrowing 3,687.5 m of clear beam by 0.05 m at 1.0 m depth saves 4,608.014 kN at 24.992618 kN/m³. Every other component weight is checked for equality across widths. The 1,044 kN line load per level is separate from the 720 kN each of partitions and finish. Occupied levels carry 4 kPa of live load. The accessible roof carries 1.5 kPa. Full D + L carries all 46,800 kN of live load, D + 0.5L is used for capacity gravity, and the live share in participating weight is 13,824 kN before support exclusions. [Component weights](Level800/Build/Components.csv) and [floor assignments](Level750/Build/Assignments.csv) document treatment of base nodes.

Roof800 is the locked pre-hardware parent. Direct800 and Compare750 placed upper hardware from the wrong reference floor and are superseded. [Receiver heights](Hardware/FloorHeight.csv) are measured upward from the lower level. The side box centre is 3.8 − 0.14 − 1.50/2 = 2.910 m. The crosshead is 3.8 − 1.0 − 0.05 − 0.590/2 = 2.455 m. Steel less displaced concrete is distributed to the same nodes for downward force and inertia. The 217,000 studs add 570.826 kN per layout. Correcting the elevation repartitions existing weight. See [receiver checks](Level750/Ends/README.md) for the geometric and load-path assumptions.

Seven layouts per width have 91 completed stages and 343 signed cases, 42 gravity paths and 84 response spectrum cases. The period uses the Rayleigh value capped at 1.25 times empirical per direction. ULS static analysis is comparative here. SLS static analysis is eligible. [Modal equilibrium](Level750/Build/Modal.csv) compares the signed base forces before combination. Restoring the gravity-state tangent increment to native supports reduces the largest CQC discrepancy across both sets from 0.45148% or less to 0.00000167% or less. The calculation retains all 40 modes and uses the same 5% damping and force scale on both sides.

## Detailing holds and references

There is 50 mm nominal side clearance with the narrower beam and 25 mm with the reference, but zero nominal clearance to the slab. The six-component wall contact sensitivity exceeds unity at 80 arms. The P36 full-cut shank check is distinct from contact, cyclic slip, the expected-strength envelope and overall stability. The [plate comparison](Level750/Plate/Comparison.csv) also shows that the alternative axial split still flags four U750 diagonals. A stronger 16Ø32 option has projected stud conflicts. The 80 confined jambs have sampled continuous tie routes, with clearances down to 0.5 mm. These are unqualified details. Eight projected wall crossings are below 25 mm per schedule. The 700 local 2,000/600 wall segments per width require a classification decision. The 12 m wall line cannot on its own justify all the segments.

1. [NBC 105:2025, Seismic Design of Buildings in Nepal, §3.2.1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=38), §§5.1–5.2 and Table 5-1 cover applicability, period and weight. [Annex A §4.2.2(c)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=88) limits column steel to 4%. [Annex A §5.1(3)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=99) gives the wall proportion. §5.5 addresses coupling beam reinforcement. Project reserve factors and the alternative contact laws are documented assumptions.
2. [ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings, §§H6.1–H6.6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) covers the encased plate, boundary and connector checks. The centre plane is a project choice. Net mass accounting alone cannot establish composite action.
3. [ANSI/AISC 360-22, Specification for Structural Steel Buildings](https://www.aisc.org/2022spec), Table J2.5, §§J4.2, J7 and J8. See the [frame assumptions](Level750/Frame/README.md) and [plate checks](Level750/Plate/README.md) for calculation limits.

## Reproduction

Run `python -B verify.py` from this folder to check the published tables. The downloaded folder includes both sets of Studio and Revit views. Add `--native` to verify all 42 exports there. Geometry omits connector and rebar solids. Native application startup is not part of the verification. [Member schedule browser guide](Level750/Views/U750/README.md).

For full replay, use the project environment and repository as working directory. Place Level750, Level800, WidthReview and the original pinned Roof800 folder beside one another under ../outputs. Keep each study separate. The source model and large action arrays remain local. Use clean destinations for regenerated models. The Hardware scripts reproduce the two common schedules from the supplied takeoff and parent. The per-width campaign verifies source identities, gravity paths, factors, members and spectra from BuildM* and SolveM* logs. The following illustrates one width. Repeat for 800.

~~~powershell
$py = 'D:/condaenvs/etabs_env312/python.exe'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$b = '../outputs/Level750'
$u = "$b/U750"
foreach ($i in 0..6) {
  & $py -B -u "$b/Build/build.py" ../outputs/Roof800/U800 $u "M$i" *> "$b/BuildM$i.log"
  if ($LASTEXITCODE) { throw 'Build failed' }
  & $py -B -u -m components.model.run_all_checks "$u/M$i" --stages GRAVITY IS_INITIAL COMBINATIONS RAYLEIGH DRIFT MODAL MRSM --states ULS SLS --workers 2 --no-compression *> "$b/SolveM$i.log"
  if ($LASTEXITCODE) { throw 'Analysis failed' }
}
& $py -B -u ../outputs/WidthReview/campaign.py $b
& $py -B -u "$b/Frame/recheck.py"
& $py -B -u "$b/Ends/run.py"
& $py -B -u "$b/Plate/recheck.py"
foreach ($c in 1300,1350) { & $py -B "$b/Frame/sizing.py" --column-mm $c }
~~~

After both studies, run `Level750/Plate/recheck.py --compare`, then `WidthReview/directions.py`, `WidthReview/verify.py` and `WidthReview/page.py` under ../outputs. Directions reproduce the full signed column action table and beam components using the generated quarter-frame archives. The Word and Excel builders are report tools. They cannot change a solver decision.
