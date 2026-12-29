# Trial F and the M5 Gorkha XY wall check

[Excel workbook](Depth650_Review_33.xlsx) · [Word review](Depth650_Review_33.docx) · [Model and calculation evidence](../../../../../../docs/validation/20261229_REVIEW33)

## Decision

Keep the seven new Trial F models separate from the active P36 histories. [TrialBuilds.csv](TrialBuilds.csv) identifies each assembled target, its Preview50 parent and its frame schedule. Each uses 56 beams of 1,250 × 1,250 mm at the same locations. The 248 affected elements increase the gross model load by 4,902.38 kN per layout. Column dimensions remain 1,300 × 1,300 mm. The single embedded plate is 55/55/50/45/40 mm on storeys 1–5 and 36 mm above. Receiver self-weight, sectional inertia, compatible mesh geometry, nodal mass and separate load ledgers were verified in the exports. Hardware mass is excluded. The gross ledger uses the existing joint volume convention. Physical solid overlaps and pointwise ETABS agreement are unresolved.

[ZoneChanges.csv](ZoneChanges.csv) lists 184 affected zones across 66 beams, including ten beams whose geometry did not change. [JointProjections.csv](JointProjections.csv) screens straight bars projected to the axes. At 48 of 54 reviewed nodes the projection suggests possible interference. The 92 column and 84 crossing beam entries share nodes. The 26 unresolved ends with no column below need separate development checks. These are potential detailing conflicts, without a modeled hook or bend. The frame archive omits wall and coupling bars. The 32 reference supports are distinct from the 79 wall base mesh nodes, including 14 physical wall support locations. Connectivity alone cannot verify new reactions.

## Analysis status

[Preview50.csv](Preview50.csv) and [Stages.csv](Stages.csv) identify the elastic source and completed stages. M2 reached 95.2991% X and 93.1323% Y in the 96-mode independent ULS analysis. Its [450 ULS wall cuts](M2_WallCuts.csv) and [450 SLS wall cuts](M2_SLS_WallCuts.csv) each envelope six cases. ULS shear at P2.1, storey 2, is 8,793.11 kN at the bottom and 9,591.88 kN at the top. Treat [axial, moment and shear results](M2_Sources.csv) as independent spectrum envelopes.

The [summary](Summary.csv) includes seven trial schedules for each of M0, M1, M2, M5 and M6. M3 and M4 have no accepted force replay at this snapshot. M2 uses FVD legs instead of CHS and therefore has ten applicable frame criteria. A missing CHS does not remove the damper or anchorage checks. [M2 by method](M2_Peaks.csv) separates gravity, ESM and MRSM using the 49 completed Preview50 combinations. Trial F has zero exceedances on the selected frame comparisons, with beam 310 at 0.999856, beam 546 links at 0.999285 and beam 251 link pitch at unity. These figures use parent forces. No Trial F reanalysis or all-member pass is claimed.

## M5 Gorkha XY

At storey 2, lower section Y12_Z4-8_X6-12, the P36 project screening equation gives 1.3 × 32,558.54 / 40,240.80 = 1.051821. It uses total pier force and a steel shear reference based on assumed 345 MPa yield. The maximum recorded steel shear alone gives 0.420799. [Signed samples](GorkhaSamples.csv) show interaction above unity at six of 376 snapshots, including both sides of the peak at 47.4575 s. The exact signed tuple was never recorded there. Independent extrema bound the share carried by steel to 47.20–52.01% at that step. The diagnostic net RC ratio remains above one throughout that interval. No interpolation was used.

The 55 mm thickness would give 0.68846 for unchanged total force and the same assumed yield. It leaves 545 mm of concrete within the 600 mm wall. This sensitivity cannot verify redistribution or reduce the archived P36 finding. Confirm material grade by thickness, local plate stability, shear transfer, collectors and connection development. The signed residual is an equilibrium check. It cannot prove that the interface transfers the recovered forces.

## Next tests and scope

[MatchedJobs.csv](MatchedJobs.csv) contains the 14 bound targets. M5 Gorkha XY comes first. Every job is held. Start with separate gravity, second-order, independent frame, ESM and MRSM verification. New nonlinear runs require motion checks, verified material assignments, device support paths and 12 signed channels at 375 cuts on every accepted step. The two selected XY windows are diagnostic. The full assessment needs appropriate motions, interchanged directions and deformation limits under [NBC 105:2025 §§5.2, 7 and 9.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf).

Studio uses [Sizing.csv](Sizing.csv) and [IFC.csv](IFC.csv). The Trial F IFC geometry stays linked to the Preview50 force identity for the fixed-force comparisons. The new target hash is in [Queue.csv](Queue.csv). The P36 and Taper17 portion retains the reviewed historical evidence used in Review 32, including 33 P36 windows. Later GitHub uploads are separate until their checks are reviewed. Geometry files are for coordination only.
