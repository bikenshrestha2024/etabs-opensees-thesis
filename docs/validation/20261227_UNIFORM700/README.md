# Uniform frame trial across M0–M6

**Decision — hold earthquake tests.** [Study dashboard](index.html) · [Calculation workbook](../../../REPORTS/STUDIES/P36_U700/ALL_LAYOUTS/UNIFORM/20261227_U700/Trial700.xlsx) · [Report](../../../REPORTS/STUDIES/P36_U700/ALL_LAYOUTS/UNIFORM/20261227_U700/Trial700.pdf)

This research trial uses M45, 700 × 1,000 mm ordinary beams, 1,200 mm square columns, CHS 406.4 × 20 mm without ribs, a 600 mm wall with one central 36 mm plate, 600 × 1,500 mm line coupling beams, fixed openings and 140 mm ShellDKGQ floors with rigid diaphragms. The [geometry register](Views/U700/Manifest.csv) separates the 296 CHS members from 80 reserved device legs across seven layouts. M0 has neither. M2 has 20 damper legs and no steel braces. The direct linear models omit the reserved hosts. No new FVD performance, connection strength, confinement or nonlinear acceptance is claimed.

## Which results to use

* [Stage ledger](Build/Jobs.csv) identifies one successful attempt per stage, layout and state. Use only U700, never the dry assemblies or Run700. The latter used legacy faces. Incomplete SLS exports after a disk write failure were isolated. M2 repeated combinations and Rayleigh verification. M0, M3, M5 and M6 repeated SLS drift and MRSM. The original failures remain in the local logs.
* [Loads](Build/Weights.csv) reconcile the assembled model, the separate D + L gravity solution on 32 physical supports, D + 0.5L capacity gravity and active seismic weight. All 1,250 column ends use 600 mm, retaining 250 original wall offsets. The independently checked beam length is 3,750 m. Relative to the parent, (0.7 × 3750 − 0.55 × 3778.75 + 3.8 × (450 × 1.44 − 300 × 1.21 − 150 × 1.5625)) × 24.992618 = 18,471.107 kN extra dead load. Confirm the 1,920 kN ordinary live load on level 25, which contributes 576 kN before any roof reclassification.
* [Periods and drift](Build/Periods.csv) use axis-specific Rayleigh data and the lesser of this period and 1.25 times the empirical estimate. The constant ULS Y period is the ceiling. ULS ESM is a sensitivity only for this 95 m tower. See [NBC 105:2025 §§3.2.1, 5.1–5.2, 7.3–7.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=51). The initial IS stability check uses a separate preload.
* [Signed modal rows](Build/Modal.csv) and [84 CQC checks](Build/Spectrum.csv) verify the gravity-tangent support recovery. Across 40 modes the worst CQC error is 0.000001375% rounded up. The first-order member envelopes and separate P–Δ drift and gravity-tangent spectrum runs are distinct. No one case sums independent modal maxima as simultaneous signed forces.
* The general shell policy is labelled LEGACY_GROSS_SHELL. The concrete field on the first-order actions is BESIDE_PLATE. In the elastic wall path, net_concrete matches E times 0.564 m and E times (0.600³ − 0.036³) for the two concrete leaves before modifiers. See [assembly](../../../components/model/assembly.py) and [section conversion](../../../components/nonlinear_time_history/wall_steel_plates.py). Separate RC and steel stiffness at common nodes assumes composite action. Neither the visual geometry nor that stiffness proves shear transfer or connector slip.

## Design decision

[Fresh action register](Frame/U700All/Sources.csv) · [Common trials](Frame/U700All/Trials.csv) · [Uniform size search](Frame/Public/UNIFORM.md) · [Column bound](Frame/U700All/Uniform/Tension.csv) · [Beam failures](Frame/U700All/BeamFlags.csv)

The 343 signed and envelope files include 49 combinations per layout. A common detailing trial considers 1,786 zones, 450 columns and an isolated 25% frame mechanism. The 0.517 and 0.30 postbuckling residuals, 2.75 adjacent-member sensitivity and 1.05 beam moment and shear factors are project assumptions. Distinguish these from the minimum code design. The separate [basis](Frame/Public/README.md) begins with an archived 550 mm force trial. Its adjacent CSVs other than U700Gravity are archived comparisons. Only Frame/U700All contains the fresh redesign.

| Trial | Zones over | Columns over | Joint strength flags |
|---|---:|---:|---:|
| Full 0.517 | 24 | 10 | 0 |
| Full 0.30 | 132 | 10 | 0 |
| Revised bars 0.30 | 116 | 10 | 0 |
| Capped 0.517 | 0 | 6 | 0 |

The revised layout still exceeds the project IS 456:2000 §§40–41 Table 20 screen at 48 beam objects. Sixty zones need more effective depth than the gross depth. In M1 at level 12 the optimistic steel lower bound reaches 4.546% for Fe500 at column 230. [NBC 105:2025 Annex A §4.2.2(c)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=88) caps column longitudinal reinforcement at 4%. The user’s 4.4% wall boundary allowance cannot change this column limit. [Annex A §5.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=101) treats wall boundaries separately.

[Beam trial bars](Build/BeamCages.csv) · [Column trial bars](Build/ColumnCages.csv) · [Joint routing](Build/JointBands.csv). Bar counts are per face and per zone. The routing check assumes straight bars through all crossing joints and continuous orthogonal bands. Its 1,100 top and bottom bands at 550 nodes are potential overlaps. The calculated inward Y shift, up to 128 mm, has not been applied. Recalculate depth, joint shear, anchorage, bar continuity, hooks and lap locations before detailing. Do not fabricate from these schedules.

Both [fixed-force candidates](Frame/U700All/Uniform/FirstClear.csv) clear the frame screen with 1,300 mm columns. Both [conflict with hardware](Ends/Alternatives.csv). Holding 70 mm toe and 150 mm head projections, the 800 × 1,000 mm candidate needs each girder moved 50 mm to preserve its 25 mm side gap. Even after allowing the head shift, 41.09 mm per end is missing for the protected middle zone. At 700 × 1,150 mm the crosshead needs a 150 mm drop to preserve the 50 mm gap. End clearance is short by 92.18 mm. Before hardware these add approximately 18.81 and 19.27 MN respectively over U700. No changed-size force or fit is accepted.

## Load path and earthquake gate

1. [Brace checks](Ends/README.md) use the [fresh actions](Ends/FreshStatus.csv) and an independent local crosshead study. Verify finite gusset rotation, weld and diaphragm development, receiver anchorage and concrete failure, especially the shared M4/M6 FVD nodes. Positive assembly margins do not qualify the shortened free tube. Include hardware mass and flexibility in a new analysis.
2. [Plate and jamb study](Plate/README.md) · [Fresh boundary triggers](Plate/U700_CommonBoundaries.csv) · [Rejected angle change](Plate/Angle.md). Four M5 level 4 beams reach 1.00508 at 16.60°. The 16.70° nominal trial has only 0.202 mm cover reserve. All 200 tested paths hit the jamb obstruction. Gross properties trigger confinement at 76 seats, net at 80. No opening moved.
3. [AISC 341-22 §H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) allows two-sided concrete encasement with steel or composite boundary members. It does not prescribe a 36 mm centred plate. Check expected strength of the active RC and steel system for surrounding members, elastic plate buckling under §H6.5c, all-edge attachment under §H6.6c and local tension and collective shear separately under §H6.6d. The smaller expected shear resistance of the panel or plate governs the collective connector check. The full steel benchmark is an upper sensitivity. The local elastic concentration 3.879 needs a qualified redistribution law despite a 0.799 average. See [Wang et al.](https://doi.org/10.1016/j.engstruct.2018.01.050) and [Ji et al.](https://doi.org/10.1061/JSENDH.STENG-11803). Their thinner tests support the concept only.
4. Clear the frame, joints, slabs, local pier exceptions and cyclic load path together before the 56 paired peak tests and full bidirectional Northridge analysis. Carry pre-peak history forward. No full event, recorded energy, physical damper calibration or foundation design is included.

## Reproduction

Use the project Conda interpreter from the repository root with assertions enabled. Copy these scripts and registers into a separate writable results folder. The source audits, pinned parent, combination artifacts and archived connection studies are local dependencies. Do not overwrite a populated study. The first two geometry passes rebind the verified wall-edge plan to each new frame hash. Only the last pass sets the trial self-weight faces.

~~~powershell
$r = '../outputs/Trial700Replay'
$p = '../outputs/Common550_CHS406x20_P36'
$layouts = 'M0','M1','M2','M3','M4','M5','M6'
python -B "$r/Build/build.py" $p "$r/Dry" "$r/Run700" @layouts
python -B "$r/Build/physical.py" $p "$r/Run700" "$r/U700" @layouts
foreach ($m in $layouts) {
  python -B -m components.model.run_all_checks "$r/U700/$m" --stages GRAVITY IS_INITIAL COMBINATIONS RAYLEIGH DRIFT MODAL MRSM --states ULS SLS --workers 2 --no-compression
  if ($LASTEXITCODE -ne 0) { throw "Review $m before postprocessing" }
}
python -B "$r/Build/ledger.py" "$r/U700" "$r/Frame/Public/U700Gravity.csv" "$r/Build"
python -B "$r/Build/spectrum.py" "$r/Build" "$r/U700"
python -B "$r/Frame/Public/uniform700.py" "$r/U700" "$r/Frame/Recheck" --extra
python -B "$r/Build/cages.py" "$r/U700" "$r/Frame/Recheck" "$r/Build"
python -B "$r/Ends/fresh.py" "$r/U700"
python -B "$r/Ends/alternatives.py" "$r/Frame/Recheck/Uniform/FirstClear.csv"
python -B "$r/Plate/replay.py" "$r/U700"
python -B "$r/Plate/angle.py" "$r/U700"
~~~

The [view exporter](Views/U700/README.md) regenerates the IFCs and both Studio editions. The Downloads bundle provides those files directly. Use the 700 mm review independently from the older 550 mm Studio inputs. All projects are geometry-only copies.

Run `python -B docs/validation/20261227_UNIFORM700/verify.py` to check the published tables, without the local solver files.
