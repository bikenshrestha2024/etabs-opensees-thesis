# Common M45 reinforcement for M0–M6

**Use for thesis comparison only.** Both the section checks and the fit checks matter. The proposed cages are common at corresponding physical positions. They have not been incorporated in a nonlinear material model or approved for fabrication.

[Open the local dashboard after downloading](../../REPORTS/STUDIES/CHS457/index.html#m45-bars) · [Model audit](../../REPORTS/STUDIES/CHS457/Reactions45/Materials.csv) · [Equilibrium](../../REPORTS/STUDIES/CHS457/Reactions45/Summary.csv) · [M60 comparison](CHS457_RECHECK.md)

## Which schedule to read

| Member | Common proposal, mm | What sets it |
|---|---|---|
| [750 ordinary beams](CHS457_BEAM_BARS.md) | 480 × 1,000. Read the [start, middle and end marks](../../REPORTS/STUDIES/CHS457/BeamBars/Members.csv) with the [bar key](../../REPORTS/STUDIES/CHS457/BeamBars/Marks.csv). Use four-leg Ø12 links at 100 or 75. | Mean combined top and bottom areas fall from 7,441 to 6,362 to 4,886 mm² over levels 1–11, 14–18 and 19–23. Retain local transfer and cap marks at 12, 13, 24 and 25. The beam 387 shear-stress ratio is 0.99896 with the retained pull allowance. |
| [450 columns](CHS457_COLUMN_BARS.md) | Both square sections 1,100 and 1,250 use 40Ø32 on levels 1–13 and 40Ø25 from 14. Stagger reducing couplers in 14. Six-leg Ø16 at 100 throughout. | Uniform 40Ø25 was inadequate. Four storey 12 joints have extra ties. [Joint table](../../REPORTS/STUDIES/CHS457/ColumnBars/Joints.csv) |
| [225 wall positions](CHS457_WALL_BARS.md) | 600 gross, 28 central plate. 2, 4 and 6 m pier schedules on 1–5, 6–13, 14–25. | The governing net ULS MRSM shear ratio is 0.95621. ULS ESM still exceeds the full concrete limit at three level 13 cuts each in M3 and M5. |
| [100 coupling beams](CHS457_COUPLING_BARS.md) | 600 × 1,500. Per diagonal, 18Ø32 at 1–10, 12Ø32 at 11–24 and 27Ø20 at 25. Ø16 hoops at 50. | The diagonal area check reaches 0.911. The roof mark has a different angle and bar count to fit the vertical envelope. Group width and wall anchorage remain unresolved throughout. |

## Evidence and interpretation

1. The concrete is M45 for beams, columns, slabs, walls and explicit coupling beams. Use Fe500 for this reinforcement trial. Each source script has two stiffness branches. Check beam and column E, both coupling segments per beam, effective wall E, slab membrane rigidity and the centred plate against the pinned scripts. Only CHS 457.2 × 19.05 steel legs and their weight change in the archived transformation. M0 and M2 have no active steel brace legs.
2. The [238 signed equilibrium checks](../../REPORTS/STUDIES/CHS457/Reactions45/Balance.csv) reconcile the 32 supports, base forces and direct base loads. They verify the source actions. **Size reinforcement from member end forces and wall cuts.** A support reaction cannot prescribe an individual upper beam cage. Full gravity and seismic mass remain distinct. The 38 design and comparison cases per layout include gravity, factored gravity, ESM and scaled MRSM for ULS and SLS. MRSM governs the design comparison. Retain ULS ESM in the reinforcement envelope to expose local maxima. SLS strength ratios alone do not settle crack widths and deflections.
3. Keep the eight initial IS 16700:2023 §7.2(d) cases per layout outside bar selection. See [wall diagnostics](../../REPORTS/STUDIES/CHS457/WallBars/Summary.csv) and [coupler diagnostics](../../REPORTS/STUDIES/CHS457/CouplingBars/Summary.csv). Neither a diagnostic overrun nor a converged initial state is a substitute for stability verification. Keep [Annex B and IS comparisons](CHS457_DETAIL.md) separate. Do not transfer a passing ratio from R84 history or M60 to this schedule.
4. The original M45 global stiffness model adds plate stiffness to a gross RC shell. Wall strength is screened on the remaining concrete with separate gross and perfect-bond results. A matched M45 net-stiffness rerun, validated transfer, 3D detailing, foundation and cyclic checks are needed before adoption. Updated steel can change probable strengths and failure mechanisms. Include the weight of any added concrete projections when updating the structural domain. Reassess for moved outriggers. No LTHA or NLTHA result is implied.

The primary reference is the Department of Urban Development and Building Construction, [NBC 105:2025, Seismic Design of Buildings in Nepal, Annex A §§4–5](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=82). The family notes identify the clause, geometry assumptions, trial criteria and limits.

## Independent cross-check of Claude’s lighter trial

The separate [CHS 406.4 × 19.05 study](20261226_PAPERS_AGAINST_DESIGN/README.md) now has a saved design file in each of M0–M6. This is a read-only review of `Common480_CHS406x19_P28/M*/09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_190621/Reinforcement_Design.json`. All seven model hashes match their corresponding model data. The common schedules and envelope rows are identical for all four families. The rows use M45, including the slab checks. Do not count the same common maximum seven times. Its walls also reference elastic histories. The proposed CHS457 reinforcement on this page is a different steel schedule.

| Layout | Model SHA-256 prefix | Design SHA-256 prefix | Active brace legs | Brace ratio in file |
|---|---|---|---:|---:|
| M0 | 10c6ea841cf8 | 96f0331bc459 | 0 | — |
| M1 | 23be5b4945fe | 85a20c2a0fcf | 20 | 0.94684 |
| M2 | fa9081fbfa3d | bb73fb04e3dd | 0 | — |
| M3 | 4d766cb69658 | fabd58e301c6 | 56 | 0.81527 |
| M4 | d8c0546ac6ba | 3addce9d3ac1 | 36 | 0.83667 |
| M5 | 21a0232f3444 | ae69a6633c35 | 112 | 0.78306 |
| M6 | a2da2afc89f8 | 54612e67058b | 72 | 0.80222 |

The lighter trial reports no unsatisfied rows for the four families. Its beam peak is 0.99999493, column peak 0.99982030, wall peak 0.72989135 and coupling peak 0.99706752. Each file states `approved=false`. These near-unity ratios leave little room for revised anchorage or mass. The lighter trial retains Ø20 @ 100 in both directions throughout. Its end bars reduce from 12Ø32 to 18Ø16 per 400 mm of boundary above storey 5. It has 45 common end-zone rows above the 4% practical guide, 100 local L/t exceptions and 88 diagonal-required positions whose recorded cage widths are below 300 mm. These details call for separate verification.

### Why the wall shear results differ

At M3, storey 13, Y6, the lighter design stores 7,934.95 kN for the **concrete portion**. The [case checker](../../components/nbc105/case_check.py) uses that portion for its NBC concrete check and retains the plate check separately. Its ratio on gross thickness is 0.66245. Applying its own assumed steel-to-concrete shear ratio of 0.513722 gives an equivalent whole-wall estimate of 12,011.32 kN. Against the M45 gross section alone that is 1.00277, rising to 1.05185 on net thickness. The Y12 and Y18 estimates are also just above unity. This is an inferred total from a common envelope, not a signed force recovery. It does not prove any individual layout fails.

For CHS457, [the cut record](../../REPORTS/STUDIES/CHS457/WallBars/Checks.csv) at the corresponding M3 pier gives 13,138.58 kN total, 1.09688 gross, 1.15057 net and 0.75769 on the bonded RC portion alone. Both studies' concrete-only portions fall below the limit if the interface works. The full-force screen deliberately withholds plate credit. The two methods and force sources differ. No isolated effect of switching brace diameter can be inferred. Confirm connection capacity and slip before relying on shared action.

## Reproduce

With the original R84 P28 source folder and the matched CHS457 study folder, call `components.nbc105.chs457_bars.build(source, study)` from the project environment. This reads the archived force records, checks the seven trial identities and recalculates all five folders. Publish with `components.nbc105.chs457_report.publish(study)` after review. The reviewed GUI and both Studio panel routes share the same report. Select **M45 · Common bars by storey** and choose a storey. The shipped CSVs and local HTML work without the raw solver folders.
