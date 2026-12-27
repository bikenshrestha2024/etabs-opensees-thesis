# Member4000 · Damped outrigger study

[Interactive results](index.html) · [Excel](../../../REPORTS/STUDIES/MEMBER4000/ALL_LAYOUTS/BEAM800X1050/20261227_MEMBER4000/Member4000.xlsx) · [Word](../../../REPORTS/STUDIES/MEMBER4000/ALL_LAYOUTS/BEAM800X1050/20261227_MEMBER4000/Member4000.docx) · [PDF](../../../REPORTS/STUDIES/MEMBER4000/ALL_LAYOUTS/BEAM800X1050/20261227_MEMBER4000/Member4000.pdf)

This is the seven-layout **global member comparison**. Every model has 25 floors at 4.00 m, 800 × 1,050 mm beams, 1,300 mm square columns, M45 concrete and Fe550 longitudinal bars. The opening coordinates are fixed. Each layout uses 100 explicit 600 × 1,500 mm coupling beams, 600 mm walls with an embedded 36 mm vertical web and 140 mm ShellDKGQ slabs with rigid floor diaphragms. Steel displaces concrete, leaving 282 mm each side of the web. P36 shares deformation with the wall. In-plane frame joints and the plate interface transmit forces ideally. Local receiver, stud, anchorage, bond, slip, buckling and fabrication checks are outside this model. No separate receiver or stud masses were added. These simplifications limit the conclusions to the assumed system.

## Findings

- The direct common schedule clears the included beam, column, joint, wall, coupling diagonal, brace, plate and slab screens. Beam 793 at level 3 and the 140 mm gravity slab are within 0.1 percentage point of their respective limits. The 36 roof joint directions are exempt from the project's column-to-beam hierarchy check.
- [The adjacent member comparison](Frame/README.md) still gives 28 flagged beam zones on 14 beams at levels 12 and 13. Applying the larger support reaction to both ends gives 36 flags. These are overlapping comparisons. The 2.75 multiplier in [NBC 105:2025 Annex B §6.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117) concerns steel bracing. Its applicability to this hybrid RC frame requires an engineering decision. A nominal yield cap is a sensitivity only. Four joint directions in the amplified cases depend on through-joint steel. [900 × 1,050 mm](Frame/Common/AnnexB/BeamSensitivity.csv) clears one frozen-action check. It has no updated global forces and is not adopted.
- [Walls, coupling beams and braces](MemberChecks/README.md) use combined layouts for the RC schedule. Local end piers have 2.0 m length and 0.6 m thickness. Keep the 100 local classifications per layout open. [IS-based project sensitivities](MemberChecks/SideChecks.csv) flag 22 gross or 114 net pier rows of 1,575, and 456 coupling rows of 700 at the 2 MPa comparison threshold. Count each alternative separately.
- [Northridge diagnostics](Smoke/README.md) used XY only. The strict M2 RC test accepted all 48 steps of 0.0025 s to 0.120 s. It uses Common/Direct and the R96 coupling schedule with 120 extra confined wall ends. The [tolerance replay](Smoke/M2_Comparison.csv) covers only the first 0.020 s. The nonlinear wall mesh differs from the elastic wall edge discretization. No full record, damper optimization, qualification or construction approval is claimed.

## Inputs and results

[Sections](Build/Sizing.csv) · [Device positions](Build/LegsM2M4M6.csv) · [Loads by floor](Build/Assignments.csv) · [Self-weight](Build/Components.csv) · [Gravity and mass](Build/Weights.csv) · [42 load checks](Build/Paths.csv) · [91 stages](Build/Jobs.csv) · [343 combinations](Build/AppliedFactors.csv) · [Periods and drifts](Build/Comparison.csv) · [Spectral equilibrium](Build/Spectrum.csv)

Gravity includes occupied live load of 4 kPa and 1.5 kPa at the accessible roof. Seismic weight retains 30% of occupied live load, with zero roof live load. Finishes and partitions each use 1.5 kPa. Wall line assignments of 7 and 4 kN/m are held constant, pending confirmation for the taller storey. The net diaphragm area is 480 m². M0 has no outriggers. CHS counts for M0 to M6 are 0, 20, 0, 56, 36, 112 and 72. All tubes are 406.4 × 20 mm, ribless and 5 m work point to work point. FVD counts are 0, 0, 20, 0, 20, 0 and 40. No parallel surrogate brace is active. Each device keeps a provisional host weight of 16.87 kN. A device supplies no velocity force credit in the static and modal comparison. Its nominal coefficient is 5,200 kN·(s/m)^0.4 with α = 0.4 and K = 362,478.461 kN/m. The 0.120 s response is insufficient for force, velocity or stroke sizing.

ULS X uses the direction-specific Rayleigh period and Y uses the empirical cap of 1.99927 s. The 40-mode spectrum checks exceed 91% effective mass in both directions. Design combinations use a separate 48-mode calculation. The scaled spectrum shears reach the equivalent static minimum. The largest corrected CQC discrepancy is 0.000001914%. The audit retains raw values. [NBC 105:2025 §§3.2.1–2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=38) allows ESM for SLS. At 100 m and these periods use the ULS static results as a comparison. [Drift limits in §5.5.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=60) are 2.5% ULS and 0.6% SLS. The modal and static maxima remain below them.

[Frame branches](FrameResults.csv) · [Direct beams](Frame/Common/Direct/Beams.csv) · [Direct columns](Frame/Common/Direct/Columns.csv) · [RC walls](MemberChecks/CommonWalls.csv) · [Diagonal cages](MemberChecks/CommonCB.csv) · [Checks by action family](MemberChecks/ByMethod.csv) · [FVD histories](Smoke/RCM2_1798367134269620000/FVD.csv) · [Base equilibrium](Smoke/RCM2_1798367134269620000/BaseCheck.csv)

## Reproducing the comparison

Use the project Python environment at the repository root. The compact package contains scripts, summaries and member tables. Native source exports, ground motions, workstation paths and large solver archives stay local. In a fresh study folder alongside the verified Level800 source, preserve the Build, Frame, MemberChecks and Smoke subfolders. For a fresh assembly, run the following with assertions enabled, adjusting the study path. Do not reuse a finished case folder for a different design.

```powershell
$M = '../outputs/Member4000'
foreach ($n in 0..6) {
  python -B "$M/Build/build.py" "M$n" Cases > "$M/BuildM$n.log"
  if ($LASTEXITCODE) { throw "Assembly failed for M$n" }
}
python -B "$M/Build/hosts.py" M2 M4 M6
python -B -m components.model.common_sections "$M/Cases"
python -B "$M/Build/gravity.py" "$M/Cases" "$M/Build"
python -B "$M/Build/solve.py" 2 0 1 3 5 2 4 6
python -B "$M/Build/assignments.py" "$M/Cases" "$M/Build"
python -B "$M/Build/review.py"
```

The solver reads the verified assembly log BuildM0.log through BuildM6.log. Capture each build's standard output in that file. Follow the Frame, MemberChecks and Smoke guides for postprocessing. The independent Fe500 vs Fe550 elastic comparison changes only the unused grade label on the 1,400 elastic beam plans. Reinforcement design and the confined nonlinear probe explicitly use Fe550.
