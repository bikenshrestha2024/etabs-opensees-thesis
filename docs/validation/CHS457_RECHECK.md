# CHS457 and P28 across M0–M6

[Paired runs](../../REPORTS/STUDIES/CHS457/Recheck/Matched.csv) · [Wall comparison](../../REPORTS/STUDIES/CHS457/Recheck/WallCases.csv) · [Full M60 actions](../../REPORTS/STUDIES/CHS457/Recheck/Forces_Layouts.csv) · [M45 reference](CHS457.md)

**Keep both alternatives under review.** The six M45 gross-section flags disappear when the plated walls change to M60 with a net concrete stiffness model. Three M3 cuts still need verified load transfer. The proposed connection hardware and anchorage changes have not been added to the tower. No tower histories were run. The previous R84 motions refer to a different brace and reinforcement record.

## What was rerun

There were seven new M45 runs and seven new net M60 runs. Within each layout the 112 recorded reference files matched the archived version byte for byte. The M60 runs have distinct model receipts. Each has 36 static and 12 spectral captures. Check [initial cases](../../REPORTS/STUDIES/CHS457/Recheck/Forces_Initial.csv), [spectra](../../REPORTS/STUDIES/CHS457/Recheck/Forces_Spectra.csv) and [modal replay](../../REPORTS/STUDIES/CHS457/Recheck/Modes_Audit.csv). Signed modal wall actions are summed on a cut before CQC. All 84 spectrum replays reproduced the recorded period, base shear and drift at saved precision. This is a numerical repeatability check of the same assumptions.

| Layout | Steel legs | Damper positions | M45 ULS ESM gross flags | M60 gross flags | M60 net flags with no plate credit |
|---|---:|---:|---:|---:|---:|
| M0 | 0 | 0 | 0 | 0 | 0 |
| M1 | 20 | 0 | 0 | 0 | 0 |
| M2 | 0 | 20 | 0 | 0 | 0 |
| M3 | 56 | 0 | 3 | 0 | 3 |
| M4 | 36 | 20 | 0 | 0 | 0 |
| M5 | 112 | 0 | 3 | 0 | 0 |
| M6 | 72 | 40 | 0 | 0 | 0 |

The 32 foundations, positions, openings, 480 × 1000 mm beams, 1100 and 1250 mm square columns, 140 mm slab, explicit 600 × 1500 mm coupling beams, 457.2 × 19.05 mm rib-free CHS and centred 28 mm plate stay fixed. Only the plated concrete has the revised material card. The other concrete remains M45. Keep the assumed mass density and the existing plate mass correction. The full D + L reaction, NBC weight and preload are independently matched within 0.001 kN between trials. The largest vertical balance residual is below 0.000173 kN. Storey 25 is occupied. No additional live-load reduction or roof reinterpretation was applied. Cd 5200 and α 0.4 remain device study inputs. Linear results cannot verify final device force, heating or stroke.

- Apply [NBC 105:2025, Seismic Design of Buildings in Nepal](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf), §§3.2, 3.6, Table 5-1 and Chapters 6–7 as in the [linear study](CHS457.md). Use ULS MRSM for the linear design comparison and ULS ESM for scaling and diagnostics. Retain SLS checks under both methods. Across 40 modes the lowest reported directional participation was 92.983%. Multiply force bounds by max(1, ESM / raw MRSM), with maximum factor 1.572222. Keep displacements on their own basis.
- The eight initial checks per layout use BIS, *IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings*, §7.2(d), 1.2D + 0.5L ± 1.5E for each horizontal axis and eccentricity sign. Peak initial amplification was 1.01798. Applying member screens to that diagnostic produced 32 gross wall, 60 brace and 552 coupling flags. They stay visible outside the NBC design counts. The separate IS fixed-reference wall screen has 688 ULS ESM and 552 ULS MRSM flags. Those numbers reuse the saved IS limits, with no fresh axial stress reclassification. Annex B capacity design remains a separate sensitivity.
- Maximum M60 drift across X, Y and layouts was 1.3261% ESM and 0.7395% MRSM at ULS, 0.2156% and 0.1437% at SLS. A drift check does not establish strength or detailing.

## How the wall trial works

The M45 reference keeps its archived shell representation. The alternative changes both grade and the concrete stiffness model. The difference therefore cannot be attributed exclusively to higher strength. M60 is a research choice. See IS 16700:2023 §5.7.1.2 and Annex C item (n) for material and adjoining-grade review. The adjoining grade ratio here is 45/60 = 0.75. Confirm mix, stiffness, density and interface details for the actual project.

The plate is centred in 600 mm overall thickness, leaving two 286 mm leaves. For gross thickness g = 0.600 m, plate t = 0.028 m, take h = √[(g³ − t³)/(g − t)] and E* = Ec(g − t)/h. These match the two leaves' extensional and bending stiffness for common curvature and Poisson ratio. The project uses Ec = 5000√fck MPa (IS 456:2000 §6.2.3.1). The resulting h = 0.614479 m and E* = 36,052,457 kPa are numerical section inputs only. Physical drawings retain 600 mm. Keep modifiers 0.50 and 0.70, ν = 0.2, zero section density and the existing mass source. The [OpenSeesPy shell element](https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html) and [elastic membrane plate section](https://openseespydoc.readthedocs.io/en/latest/src/elasticMembranePlateSection.html) retain shared nodes. Neither interface slip, contact separation nor concrete cracking evolution is measured by this model.

### Equivalent static shear at storey 13

Use [NBC Annex A §§5.1–5.2, printed pp. 76–77, Eqs. 5.2.1–5.2.4](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99). The rectangular comparison uses d = 0.8L, and a stress ceiling of 0.62√fck MPa. The standard gives an RC check. The gross, net and bonded cases shown here are alternative assumptions for the embedded plate. The gross screen credits the full thickness. The second assigns all shear to 572 mm. The third uses the net RC action from the fully bonded model. None proves composite action.

| Layout | M45 gross peak | M60 gross | M60 all shear on net web | M60 bonded RC peak |
|---|---:|---:|---:|---:|
| M3 | 1.09688 | 0.96095 | 1.00799 | 0.68491 |
| M5 | 1.03147 | 0.90042 | 0.94450 | 0.64241 |

At M3 Y6 the 6 m pier has 13,291.04 kN total versus a net limit of 13,185.74 kN. The same signed cut gives magnitudes of 9,031.00 RC, 4,214.54 plate and 45.50 kN corner. The minimum shear bypass at fixed forces is 105.30 kN, or 2.50% of that plate action. Y12 and Y18 need 5.27 and 104.48 kN. These lower bounds do **not** size connectors. Verify the actual interface demand, local concentrations and load reversal. See [paired cuts](../../REPORTS/STUDIES/CHS457/Recheck/Transfer_Walls.csv).

[Web checks](../../REPORTS/STUDIES/CHS457/Recheck/Web.csv) cover 225 pier positions × seven layouts × seven action families × two models. The original comparison assumes both faces have Fe500 Ø20 at 100 mm horizontally and vertically. Use the web ratio on gross area, excluding edge steel, for the vertical percentage in Eq. 5.2.2. Keep the gross minimum area. At or above the section limit the area cell says SECTION. M60 gross horizontal steel demand reaches 85.59% of provision outside the initial diagnostic. Bar area cannot cure the three net section flags. There remain 700 local 2 m end-pier exceptions to L/t ≥ 4 when treated individually. The 600 mm thickness and openings remain fixed.

## Wall reinforcement from analysis

[225 pier schedules](../../REPORTS/STUDIES/CHS457/Recheck/Horizontal_Piers.csv) · [238 reaction balances](../../REPORTS/STUDIES/CHS457/Recheck/Reactions_Balance.csv) · [Horizontal steel by action](../../REPORTS/STUDIES/CHS457/Recheck/Horizontal_Actions.csv) · [Vertical checks](CHS457_VERTICAL.md) · [Opening bars](../../REPORTS/STUDIES/CHS457/Recheck/Horizontal_Openings.csv)

**The uniform Ø20 at 100 mm in both directions was an assumption.** It remains in Web.csv for comparison only. The new schedule uses the recorded cut actions in the M60 alternative. It is a proposal at fixed actions. It has not been substituted into a nonlinear model.

[Base equilibrium](CHS457_REACTIONS.md) was checked for 34 signed combinations per layout. The remaining two static captures are preloads. At M3 gravity the 14 core support reactions total 124,526.017 kN upward. Deduct 865.376 kN applied directly at those nodes to recover 123,660.641 kN across the nine base pier cuts. The other 18 supports belong to columns. The largest difference in any core force component was below 9 × 10⁻¹¹ kN. Use the cut at the actual storey, including the planes through openings. Neither a divided base reaction nor summing CQC magnitudes would reproduce those forces.

### Selection

1. Use [NBC 105:2025 Annex A §§2.1–2.2, 5.1–5.4, printed pp. 58 and 76–78](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99). Verify Fe500 steel ductility and material certificates. Start from the guaranteed gross minimum vertical web ratio 0.0025, expressed as pt = 0.25 percent in Eq. 5.2.2. The program verifies the separately designed web meets that minimum. It takes no additional shear credit for the larger chosen vertical ratio or the boundary bars.
2. For each recorded magnitude Vu, use d = 0.8L. Solve Eqs. 5.2.1–5.2.4 on the gross, net all-shear and bonded RC assumptions. At or beyond the stress ceiling, mark SECTION. Otherwise total horizontal area per metre is the greater of 1,500 mm² and (Vu − τc t d) × 1000 / (0.87 fy d), with Vu in N. A spacing s provides 2 × (π db²/4) × 1000/s across both faces. The SLS comparisons use the same resistance screen and do not establish crack widths.
3. Use the highest valid area requirement in each five-storey band across all layouts and like pier lengths. Keep net section flags even where the gross or bonded area can be calculated. Choose the smallest single diameter among 12, 16, 20 and 25 mm that covers the largest finite demand at 100 mm pitch. Then choose the coarsest adequate pitch in 25 mm increments through 300 mm. This is the study's detailing menu. The code spacing and minimum steel checks remain independent. This selected Ø20. The design pitch uses factored gravity and ULS MRSM. The proposed schedule includes additional steel for the ULS ESM comparison where it requires a tighter pitch. The initial P–Δ combination stays separate.
4. [Boundary and vertical steel](CHS457_VERTICAL.md) use axial force, bending, joint steel and edge stresses. In-plane and transverse response use the section assumptions described there. The largest design screen ratio is 0.979. Check 129 boundary triggers, 20 positions above the practical 4% steel guidance, and the separate 347 initial diagnostic exceptions. The layout-independent schedule provides two end zones per pier regardless of the trigger. Verify continuation, laps and confinement before any adoption.
5. Apply [Annex A §§5.6–5.9, pp. 79–80](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=101). For each of 100 fixed openings use a conservative count of floor(clear dimension / pitch) + 1 interrupted bars per face. Use the larger interrupted web area from the two adjoining piers and replace half per edge per face, rounded up to Ø25 bars. The area allowance is additional to the schedule. Continue vertical bars for the full storey and develop horizontal bars beyond the opening. Confirm the actual sill or floor load path, existing edge bars, boundary cage space and coupling beam anchorage. The table cannot verify their fit.

**Opening detail that must change before use.** On storeys 1–5 the interrupted vertical web allowance is 12 extra Ø25 per jamb per face. The adjacent 2 m pier already has 24 Ø25 in its 400 × 600 mm end. Putting all the extra bars inside that same end gives 48 × π × 25² / (4 × 400 × 600) = 9.82%. This exceeds the 6% ceiling in [NBC Annex A §5.3(4), printed p. 78](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=100). Do not stack these schedules in one zone. Reconcile the actual interrupted bar lines, cage and anchorage in a coordinated jamb design. Do not count the same bar twice. The separate area and axial checks do not clear this conflict.

### Common schedule for each layout

All pitches and diameters are in mm. Horizontal pitch is for Ø20 on **each face**. Vertical bars are for the central web on each face. End quantities are per boundary zone across the two concrete leaves. See [the band forces and areas](../../REPORTS/STUDIES/CHS457/Recheck/Horizontal_Bands.csv) and [end reinforcement](../../REPORTS/STUDIES/CHS457/Recheck/Vertical_Bands.csv).

| Pier length | Storeys | Vertical | Horizontal design pitch | Pitch including ESM | Each end | Trial links |
|---|---|---|---:|---:|---|---|
| 2 m | 1–5 | Ø32 @ 150 | 150 | 150 | 24 Ø25 | Ø16 @ 60 |
| 2 m | 6–10 | Ø16 @ 120 | 175 | 175 | 28 Ø16 | Ø16 @ 60 |
| 2 m | 11–15 | Ø20 @ 200 | 225 | 200 | 20 Ø16 | Ø16 @ 60 |
| 2 m | 16–20 | Ø20 @ 200 | 300 | 300 | 20 Ø16 | Ø16 @ 60 |
| 2 m | 21–25 | Ø20 @ 200 | 300 | 275 | 20 Ø16 | Ø16 @ 60 |
| 4 m | 1–5 | Ø20 @ 100 | 150 | 125 | 60 Ø20 | Ø16 @ 70 |
| 4 m | 6–10 | Ø12 @ 100 | 175 | 175 | 32 Ø20 | Ø16 @ 70 |
| 4 m | 11–15 | Ø12 @ 150 | 175 | 150 | 32 Ø16 | Ø16 @ 70 |
| 4 m | 16–20 | Ø12 @ 150 | 300 | 275 | 32 Ø16 | Ø16 @ 70 |
| 4 m | 21–25 | Ø12 @ 150 | 275 | 225 | 32 Ø16 | Ø16 @ 70 |
| 6 m | 1–5 | Ø20 @ 150 | 150 | 150 | 76 Ø20 | Ø12 @ 50 |
| 6 m | 6–10 | Ø16 @ 100 | 200 | 200 | 48 Ø20 | Ø12 @ 50 |
| 6 m | 11–15 | Ø16 @ 100 | 125 | 100 | 48 Ø20 | Ø12 @ 50 |
| 6 m | 16–20 | Ø16 @ 150 | 300 | 300 | 36 Ø16 | Ø12 @ 50 |
| 6 m | 21–25 | Ø16 @ 150 | 175 | 150 | 36 Ø16 | Ø12 @ 50 |

For example the 6 m band at storeys 11–15 has 10,978.1 kN governing gravity and MRSM envelope shear. It needs 4,755.4 mm²/m across both faces. Ø20 at 125 mm supplies 5,026.5 mm²/m. The 13,291.0 kN ESM comparison calls for 5,838.5 mm²/m on the gross section. Ø20 at 100 mm supplies 6,283.2 mm²/m. **The three M3 net-section exceptions remain** even at that pitch. The reference gross shear ceiling has no provision to erase these flags by adding steel.

Revit coordination files include a CHS457_WebTrial property set for each wall. Its schedule is shared across M0–M6. A transfer flag there refers to the common envelope. Use the governing layout in the pier table to locate its origin. These are review properties, without bar geometry or a clash-free claim.

## Detail decisions

1. [CHS joint](CHS457_END.md) and [M60 actions](../../REPORTS/STUDIES/CHS457/Recheck/End_Checks.csv). The largest ULS ESM and MRSM member indices are 0.9173 and 0.7331 on the nominal brace basis. At the separate 12,439 kN hierarchy target the 330 mm pin, eye and 40 mm shoulder indices are 0.892, 0.889 and 0.764. The thin neck elastic diagnostic is 1.528. Apex clearance, cyclic weld and steel product qualification, receiver anchorage and collector transfer remain open. The illustrative setback changes end offsets. No rigid offset or shorter effective length was credited.
2. [Plate study](CHS457_TRANSFER.md) and [M60 depth sweep](../../REPORTS/STUDIES/CHS457/Recheck/Transfer_Summary.csv). At 2.4 m extension, the ideal 5,000 psi cracked-concrete group exceeds pryout at 42 of 63 bases under each ULS method. At 4 m the peak indices are 0.782 ESM and 0.691 MRSM, but 1.111 under the IS initial diagnostic. At 5 m the last drops to 0.886. These lengths are sensitivities. The assumed raft is unverified. A 19 mm shank check alone omits edge breakout, splitting, concrete interaction, bending concentration and reinforcement development. At M3 Y6 the 100 kN/mm spring trial gives shank index 0.232 for bonded plate shear and 2.102 for the separate upper target. The ideal upper group pryout index is 1.144. Verify the actual restraint and load path under [ANSI/AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) before claiming composite resistance.
3. [Beam schedule](../../REPORTS/STUDIES/CHS457/Recheck/Frame_Schedule.csv) and [coupling cages](../../REPORTS/STUDIES/CHS457/Recheck/Coupling_Schedule.csv). At fixed actions the proposed bars reduce 132 ULS and 134 SLS ESM beam-zone flags to zero. Ten ULS coupling-area flags also drop to zero. The ULS ESM peaks are 0.999171 and 0.998663 respectively. MRSM ULS peaks are 0.896381 and 0.985608. Keep the 7 mm hoop gap and fit issues open. Review [450 column positions](../../REPORTS/STUDIES/CHS457/Recheck/Frame_Columns.csv) and [900 joint directions](../../REPORTS/STUDIES/CHS457/Recheck/Frame_Joints.csv) with the original waiver assumptions.
4. [Hook trial](CHS457_HOOKS.md) and [split-bar trial](CHS457_SPLIT.md). The compact arrangement still has 240 overlaps and 46 contacts with projected bars. Splitting the rows changes 414 end depths by up to 172.2 mm. Reject this detail because 164 of 550 distinct ends exceed unity after recalculation. The compact and split stubs would add 1,530.6 and 1,726.2 kN respectively if cast. Neither is included in the linear runs. A different termination needs a verified joint, bar layout, product and load path followed by a matched analysis.

## Reproduction

Use the approved R84 parent and archived CHS457 geometry from the [reference workflow](CHS457.md). Keep the pinned source files and reference reports in place. Use fresh folders for both solver outputs. The following calls run from the repository in the project Conda environment. Use a separate process per layout and one BLAS thread per process when parallelizing.

```python
from components.nbc105 import (
    chs457, chs457_net, chs457_recheck, chs457_forces, chs457_modes,
    chs457_walls, chs457_frame, chs457_coupling, chs457_connections,
    chs457_reactions, chs457_vertical, chs457_horizontal,
    chs457_end, chs457_plate, chs457_transfer, chs457_hooks,
    chs457_split, chs457_brace, chs457_report,
)
from components.nbc105.p28_linear import NAMES
from components.ui import chs457_material_ifc, chs457_material_studio

def reproduce(root, base, repeat, trial):
    # Path objects for R84, archived CHS457, fresh M45 and fresh NET60
    for name in NAMES:
        chs457.solve(root, repeat/"Run"/name, name)
        chs457_net.solve(root, trial, name)
        chs457_modes.replay(root, trial, name)
        chs457_forces.extract(root, trial, name, geometry=base)
    chs457_forces.combine(trial)
    chs457_walls.build(root, trial, trial/"Walls")
    chs457_modes.build(root, trial)
    chs457_reactions.build(root, trial, trial/"Reactions")
    chs457_vertical.build(trial, trial/"Vertical")
    chs457_horizontal.build(trial, trial/"Horizontal")
    chs457_plate.build(trial, trial/"Plate")
    chs457_transfer.build(trial, trial/"Transfer", net=True)
    chs457_connections.build(root, trial/"Connections", trial/"Forces/Braces.csv")
    chs457_brace.build(trial, trial/"Brace")
    chs457_end.build(trial, trial/"End", geometry=base)
    bars = chs457_frame.build(root, trial, trial/"Frame", geometry=base)
    chs457_hooks.build(trial, trial/"Hooks", frame_tables=bars)
    chs457_split.build(trial, trial/"Split")
    chs457_coupling.build(trial, trial/"Coupling", geometry=base)
    chs457_recheck.collect(root, base, repeat, trial)
    # The reference End, Transfer and Hooks tables must already be present.
    chs457_material_studio.build(base)
    chs457_material_ifc.build(base)
    return chs457_report.publish(base)
```

The local GUI uses **M60 wall trial · both Studios & Revit** in the CHS panel. The 14 native M60 files show physical geometry and material assignments only. Launch numerical work from the matched solver inputs. Link one of the seven M60 IFCs for coordination. The older 2.4 m overlay is a separate trial. The dashboard checks both view manifests and file hashes. Public reports omit local models, licensed source documents and motion records.
