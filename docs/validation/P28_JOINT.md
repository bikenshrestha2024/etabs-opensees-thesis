# P28 joint study · where brace and wall demand goes

[Open the offline comparison](../../REPORTS/STUDIES/R90/Standalone/Plate28/Joint/index.html) · [Tables and units](../../REPORTS/STUDIES/R90/Standalone/Plate28/Joint) · [Reference and design basis](P28_LINEAR.md) · [Revit coordination](R90_REVIT.md)

**Keep R90 and the 28 mm plate as the comparison reference. None of the tested connections is ready for adoption.** M2 has no steel brace. It still develops the largest frame beam ratio when plate action is reduced. Changing a rib alone cannot resolve this result.

## What changed

The common model retains a central 28 mm steel layer between two 286 mm RC leaves. Each layout has 225 piers, 100 explicit coupling beams, 750 beams, 450 columns and 32 physical foundations. Openings and section dimensions stay fixed. Layout order is M0 through M6. Steel leg counts are 0, 20, 0, 56, 36, 112 and 72. Viscous device counts are 0, 0, 20, 0, 20, 0 and 40. Cd 5200 and exponent 0.4 remain the reference schedule.

All four SHS 350 × 350 × 16 options have nominal area 26,416 mm². The earlier 70 × 18 and 90 × 14 comparison gave the same axial stiffness. Each new run retains that area. B90 uses one centred 84 × 15 mm plate on each face. B75 uses two 45 × 14 mm plates on each face at ±80 mm. Equal end springs in series with the brace give B90 at 18 EA/L per end and B75 at 6 EA/L. P90 and P75 multiply the steel layer modulus by 0.90 or 0.75. The bracket varies stiffness independently of section strength. The chosen percentages are hypotheses. They are **not** measured properties of those ribs, welds or anchor grids. The pin releases suppress brace bending in the linear force path. Section inertia enters the flexural buckling comparison.

Three levels of evidence are kept separate.

1. Global runs use condensed elastic stiffness at unchanged mass. Steel and concrete wall nodes remain tied. There is no explicit stud slip, weld fracture, plate separation, gusset yielding or cyclic face buckling in these domains. Studs, welds and boundary additions need a revised weight ledger before adoption.
2. Local connection and panel comparisons use the measured building actions and independent upper transfer targets. Projecting a force through a linear panel does not prove composite action. The local results do not feed stiffness or damage back into the tower.
3. The [saved history reader](../source/components/nbc105/p28_leg.py.md) uses only existing files. The two matched M1 R90 windows cover 3.5 s of Kocaeli and 5.5 s of Chi-Chi. Applying those recorded movements to another rib capacity is a conditional calculation. Incomplete motions and changed models cannot establish performance for any other layout. No new LTHA or NLTHA ran.

## Whole-building results

The original P28 reference is reused. Each main alternative ran independent direct OpenSeesPy gravity, initial P–Δ, ESM, MRSM and force recovery for M0–M6. M1 and M6 also ran B90P75 and B75P90 member-force cases to isolate each stiffness change. The latter four cases do not have additional drift replays. For each of the 25 combinations of layout and trial there are 49 numerical member cases, paired into gravity plus 24 envelopes. Counts below are repeated member-zone and pair checks on the stored schedule. They are not counts of distinct failed members.

| Trial | Checks | Gravity over | ESM ULS over | ESM SLS over | MRSM ULS / SLS over | Peak D/C |
|---|---:|---:|---:|---:|---:|---:|
| P28 reference | 449,275 | 0 | 0 | 0 | 0 / 0 | 0.999984 |
| B90P90 | 449,275 | 0 | 284 | 106 | 0 / 0 | 1.013912 |
| B75P75 | 449,275 | 0 | 1,296 | 480 | 0 / 0 | 1.044616 |

Only frame beams cross the primary screen. The largest ratio occurs in M2 beam 657 at ULS ESM. At B75P75 the peak ratios are 0.6194 for columns, 0.7614 for walls, 0.9848 for coupling beams and 0.7756 for steel legs. A brace member ratio below one gives no credit for a weld or a local instability. Gravity is the separate signed member combination. The full D + L benchmark and each model's seismic weight are recorded independently. The site inputs retain Aw X 2.073174515 and Y 2.203080332 m².

The 14 direct replays include 504 static domain snapshots and 168 modal envelopes. The initial sensitivity uses IS 16700:2023 §7.2(d) with 1.2D + 0.5L ± 1.5E and the project NBC ULS earthquake. The largest initial amplification was 1.01949. Across the new full runs the maximum ESM drifts were 1.3835% ULS and 0.2227% SLS. MRSM reached 0.7557% and 0.1459%. These are within the study limits of 2.50% and 0.60%. ULS ESM remains a comparison, MRSM governs the lateral design. Forty modes captured at least 93.26%. The standalone and member paths differ by up to 1.2392% in raw base shear. After each path scales forces against its own ESM reference, the 112 eccentric comparisons agree within 0.000002 kN. Do not infer identical raw modal forces or scale displacements from this agreement.

### A viva example from M6

At the same reference cut and ESM ULS load pair within each row, going from P28 to B75P75 gives the following changes.

| Response | Reference | B75P75 | Change |
|---|---:|---:|---:|
| Brace 1242 axial force, kN | 5,997.5 | 5,090.6 | −15.1% |
| Beam 642 My, kNm | 1,808.3 | 1,919.1 | +6.1% |
| Column 60 compression magnitude, kN | 24,094.5 | 24,570.9 | +2.0% |
| Y6 pier at 3.8–7.6 m, in-plane shear, kN | 6,426.6 | 6,876.3 | +7.0% |
| X12 coupling beam at 13.7 m, shear, kN | 3,486.0 | 3,397.5 | −2.5% |

Rows can come from different force patterns. Do not sum them into a free body. At beam 642 the brace-only and plate-only reductions from 90% to 75% change moment by +1.130% and +2.627% of the reference. Their additional interaction is +0.013%. For the tracked Y6 pier the plate effect alone is +4.336%. See the [204 fixed comparisons](../../REPORTS/STUDIES/R90/Standalone/Plate28/Joint/Interaction.csv) and [2,356 transfer-floor rows](../../REPORTS/STUDIES/R90/Standalone/Plate28/Joint/Transfer_floor.csv). ESM retains the governing signed branch at each reference leg. MRSM is an absolute component envelope. The common-apex table uses a conservative sum of spectral magnitudes where simultaneous signs are unavailable.

### Reinforcement and separate checks

Across all 25 sets, 2,362 repeated ESM exceedances correspond to 378 distinct beam zones in the common numbering. The [proposal](../source/components/nbc105/p28_joint_bars.py.md) changes 420 longitudinal zones and 66 hoop zones in 266 beams, including the 16 hoop exceedances. All 625 paired rows reproduce the saved peaks and counts. The proposed paired and hoop peaks are 0.999910 and 0.999904. This postprocessing trial leaves very little reserve. Recheck joint shear, column hierarchy, bar fit, development, independent 25% frame resistance and nonlinear effects before substitution.

The retained 700 local short-pier geometry exceptions, 56 roof anchorage ends and 128 hoop clearance flags stay open. The [Annex B](../../REPORTS/STUDIES/R90/Standalone/Plate28/Joint/Annex_B.csv) and [IS shear](../../REPORTS/STUDIES/R90/Standalone/Plate28/Joint/IS.csv) files are separate sensitivities. Do not combine their counts with the primary screen. Slab, joint and damper schedules come from the retained model. FVD stroke, velocity, heat and attachments still depend on dynamic demand.

## Why local checks still govern

- **Ribs and ends.** Without demonstrated restraint, the full face width ratio is 1.265 for each option. R70 passes the optimistic width screen but its peak shortening ratio in the recorded M1 windows still reaches 1.18 even with assumed restraint. At the 10,024.9 kN expected-force comparison, four 10 mm fillets over 150 mm have a ratio of 10.72. Tube shear yielding alone reaches 5.04. The 14 mm trial needs at least 1,149 mm per end and interferes with the ribs. See [leg equations, source pages and limits](../source/components/nbc105/p28_leg.py.md). AISC 341-22 §F2 is used here as a diagnostic for the steel path, not to reclassify the building.
- **Plate and connectors.** The [panel comparison](../source/components/nbc105/p28_transfer.py.md) covers 60 patterns and four edge conditions. With 100 kN/mm per stud the upper stud ratio falls from 2.468 for studs alone to 1.007 with Edge12 and 0.440 with Edge40. At 400 kN/mm per stud it reaches 1.423 on the critical Edge40 patterns. A 2 mm assumed bow also pushes combined demand above unity. Verify both boundaries, concrete anchorage and cyclic restraint. The [AISC 341-22 §H6 provisions](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) and [Commentary Fig. C-H6.2](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=455) inform the study. The figure alone cannot qualify an embedded boundary.
- **Recorded cuts.** At each of 225 pier bottoms, the signed ESM branch giving maximum absolute steel shear is paired with its concurrent RC force. There are 6,300 envelopes over the 14 runs and two states. Absolute peak steel shear falls from 3,897 to 3,023 kN. The local stud projections using those forces peak at 0.035 and 0.068. This checks a different load level from the upper transfer target. The RC-only comparison in Transfer/Joint_demand.csv must not be added to those projections.
- **Geometry.** [Revit exchange](../source/components/ui/p28_joint_ifc.py.md) covers 67 IFC files plus one separate sparse connector alternative. Face150 avoids the modelled host clashes by shortening the available steel path. Its force transfer remains unresolved. The 600 mm overlays have 16 steel or device-axis contacts per rib variant. No native Revit clash approval is implied.

## Repeat and inspect

In the main GUI or either Studio use **P28 · Whole building → Ribs & connectors**. **Run joint study** creates an isolated timestamped batch against the latest matching finished P28 baseline. Use the project environment from the repository root.

```powershell
& 'D:/condaenvs/etabs_env312/python.exe' -X utf8 -m components.nbc105.p28_joint_report '../outputs/Common480_SHS350x16_R90x14_P28' --workers 2
```

The [launcher](../source/components/nbc105/p28_joint.py.md), [recorder audit](../source/components/nbc105/p28_joint_audit.py.md) and [report](../source/components/nbc105/p28_joint_report.py.md) use the verified local source data and script hashes. The public bundle contains filtered tables and an offline HTML view. Native Tcl parity, explicit nonlinear connection elements, a revised mass run and full history verification are outside these results.
