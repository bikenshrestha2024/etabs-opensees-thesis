# M0–M6 · model setup before response histories

**Hold production analyses.** The initial review bound the 550 × 1000 mm M45 beam, 140 mm floor, 600 mm plated wall, 36 mm central steel plate and CHS 406.4 × 20 mm trial to corrected design 20261226_230155 and the separate 20261226_223525 archive. The 36 mm plate is a study alternative. No selection of a final plate or beam size is implied. The previously specified 480/P28 models are [separate comparisons](NET20_406.md). Preserve the fixed core openings. Revit and foundations are outside this stage.

## Superseding review · 20261226_230921

**Hold.** The [two-face check](20261226_FLOOR550/Hoop_review.md) found eight common beam zones with area ratios up to 1.008752 after both tension faces were considered. The updated schedule changes 124 hoop arrangements and includes elastic pier histories. See the [eight trial changes](20261226_FLOOR550/Hoop_review.csv) and the [new evidence](20261226_FLOOR550/Screen_230921.json). The historical tables below retain their own dates and assumptions.

## Previous net schedule · 20261226_230155

This supersedes the gross member table for review. The model remains on hold. The revised files contain 49 corrected cases per layout, 343 in total. The saved source basis is `BESIDE_PLATE`. The revised 2,911 common RC records match exactly across all seven designs (1,786 beam zones, 450 columns, 225 wall rows, 100 coupling beams and 350 slab rows). The 564 mm net concrete fields and plate-to-RC force ratios match the section calculation. See [scope and evidence](../source/components/nbc105/net550_screen.py.md).

| Primary check | Largest reported ratio | Governing result |
|---|---:|---|
| Beam | 0.999872 | 802, M4 ESM SLS X, elevation 22.8 m |
| Column | 0.990269 | 192, M5 ESM ULS X |
| Coupling beam | 0.999647 | X12_Z17.5_gap14-16 |
| Slab | 0.993071 | Elevation 3.8 m |
| Wall | 0.702002 | X12_Z0-2.3_X6-8, M6 |
| CHS brace | 0.886650 | 1232, M1 |
| Damper force | 0.979261 | M2, separate reduced-study demand only |

The seven nominal tables have zero unsatisfied rows. Each marks approval false. The 23:01:55 common schedule excludes elastic pier histories. Separate IS screening finds 10 wall and 72 coupling rows above the comparison limit. The 30% residual sensitivity still flags 56 apex moments and 168 beam zones. Neither sensitivity replaces a reviewed classification and demand rule.

The M0–M3 bundled generator lacks the 1.005 beam moment allowance found in M4–M6. The code copies alone cannot establish the generator used for the common table. A reported 96% gravity moment at a coarse station would imply a 1/0.96 ratio on that gravity component only. Scaling the combined earthquake moment by 1.005 needs independent evidence. Trace signed actions at the same physical cut and identify which components change before accepting any allowance.

The seven separate gravity path CSVs have five passing patterns each. They include whole self-weight and a wall line load. They differ in scope from the isolated four-source tests below. The maximum absolute vertical discrepancy in the CSVs was 1.61 × 10⁻⁹ kN. M2 and M4 have failed original job logs and newer passing files lacking a matching job receipt. Retain both. A job failure is not evidence of overstress. Verify source hashes and a corrected end-to-end trace before treating those two as closed. No NLTHA was started by this review.

[Case inventory](20261226_FLOOR550/CombinationInventory.csv) · [Design and job status](20261226_FLOOR550/DesignLedger.csv) · [Saved pattern balances](20261226_FLOOR550/PatternTransfer.csv) · [Section targets](20261226_FLOOR550/Sections.json) · [Checked builds](20261226_FLOOR550/WallSections.csv) · [Member and sensitivity summary](20261226_FLOOR550/Screen.json)

The accompanying [source weights](20261226_FLOOR550/SourceWeights.csv) use the same physical loads. The [isolated transfer cases](20261226_FLOOR550/HistoricalTransfers.csv), [M1 floor mesh](20261226_FLOOR550/HistoricalM1_L13.csv) and [M5 floor mesh](20261226_FLOOR550/HistoricalM5_L08.csv) are retained from the earlier wall stiffness basis.

## Revised assembly check

The 22:35:25 archive below predates a runtime change. The assembly signature changed from `2f9df77699` to `03e142efd2` without changing the underlying geometry and configuration hashes. All 14 revised elastic builds now match the two-leaf concrete section, unchanged steel layer and same net wall weight. ULS and SLS equivalent RC moduli are 15,285,686.886 and 21,399,961.641 kPa. The revised nonlinear helper specifies 564 mm concrete with an out-of-plane thickness modifier of 0.6701645 when the plated design is installed. Check actual generated wall elements before interpreting a transient response. An absent reinforcement input can omit the plate. Existing 22:35:25 schedules cannot be reused.

For the revised build, join verification tables independently using `python -m components.nbc105.slab550_setup ../outputs/Common550_CHS406x20_P36 ../outputs/Slab_Transfer_550/Corrected --sections`. Keep the archived floor check separate. The section command matches both build hashes and the reported mass, ULS and SLS properties. It reports missing or incorrect reinforcement fields separately from the section check. Independently select receipts carrying `wall_concrete=BESIDE_PLATE`. Never mix actions across the two assemblies. Confirm the physical SHS exclusions by ID before querying end forces. A query on an intentionally omitted element can yield an empty response, as in the original M2 load-path diagnostic. A missing active CHS is a separate model error.

## What the four surface sources do

The independent surface check used 280 slab panels and 333 original joints per floor. Each layout has 25 floors of 480 m². The assembled load on every one of the 49,000 cells across all seven layouts was compared with its area times intensity, using four corners per panel. This checks 784,000 corner contributions. Both layouts and directions of analysis require identical source accounting. Keep the 26,100 kN wall line load separate and verify which partitions it represents against the 1.5 kPa allowance.

| Source | Basis | Per floor, kN | Per layout, kN |
|---|---|---:|---:|
| Slab weight | 0.140 m × 24.992618 kN/m³ | 1,679.504 | 41,987.598 |
| Floor finish | 1.5 kPa | 720 | 18,000 |
| Partitions | 1.5 kPa | 720 | 18,000 |
| Live | 4 kPa | 1,920 | 48,000 |
| Four sources, 100% live |  | 5,039.504 | 125,987.598 |

The source-vector check preserves total and first moments. At the solver, four isolated elastic right-hand sides and the combined load give 35 cases. The worst vertical support residual is below 4.68 × 10⁻⁸ kN. The separate whole-gravity audit retains up to 0.2782 kN·m moment residual about Y against approximately 3.84 million kN·m. Do not delete small residuals. The archive uses 30% of this live load for seismic mass, independent of the full live-load check. Check the occupancy against the project schedule before release.

Apply floor pressure once. Nodes at columns, wall intersections and coupling interfaces can transfer actions directly. At the M1 interface 16,535.872 kN was already applied to attachment nodes. The remaining 109,451.726 kN reaches that cut by beams (84.803%), braces (1.400%) and slab (13.798%). On the separate first-receiver cut, 74.247% of all four sources enters beam-only nodes. See the [signed transfer tables and conventions](SLAB550_PATH.md). No 36% factor applies to the whole tower. Include shell end actions and constraints when balancing adjacent piece moments. Check the [previous joint reconstruction](NET20_EQUILIBRIUM.md).

A closed force balance does not verify that the original weight was correct. Beam clear lengths already remove 9,914.259 kN. Merged clear beam footprints still overlap 58.8225 m² of slab per level in plan. Full vertical penetration would represent 205.818 kN per level or 5,145.449 kN per layout. This is a conditional sensitivity. Establish the physical vertical insertion, slab elevations, beam overall depth, end offsets, column and wall ownership before deducting any volume. The current export flags this geometry as unverified. Never sum pairwise overlaps at a three-way intersection. Keep the actual pressure area for finish, partition and live load unchanged by an RC volume reconciliation.

## Mesh and member forces

Use the [floor reconstruction](../../components/nbc105/net550_floor.py) with a matched combined response. Prescribe vertical displacements and rotations about X and Y at the original column, wall and brace nodes. Retain the physical slab weight while using the parent's equivalent elastic stiffness. Refine each parent slab edge and beam piece together. Original source and assembly hashes, assembled load moments, interface IDs, reactions and baseline end forces are checked before comparing. Use new node IDs beyond the entire parent model. A discarded development pass reused wall node IDs and added spurious restraints. Its results are excluded. The retained tests use 67 interface nodes for M1 storey 13 and 57 for M5 storey 8 throughout.

| Peak absolute end Fz on the stated beam, kN | 1× | 2× | 4× | 8× |
|---|---:|---:|---:|---:|
| M1 storey 13 beam 287, DKGQ | 37.267 | 60.348 | 71.625 | 77.166 |
| M1 storey 13 beam 287, MITC4 | 26.161 | 58.264 | 71.065 | 77.090 |
| M5 storey 8 beam 697, DKGQ | 48.038 | 50.566 | 50.671 | 50.503 |
| M5 storey 8 beam 697, MITC4 | 36.597 | 47.903 | 50.059 | 50.324 |

Each row envelopes the original piece ends of one member under the four surface sources only. At 1× DKGQ each parent end is reproduced within 2 × 10⁻¹⁰ kN and 2 × 10⁻¹⁰ kN·m. The 4× to 8× paired DKGQ end differences over the whole floor reach 6.224 kN at M1 beam 395 and 5.403 kN at M5 beam 741. Matching fine meshes suggest discretization sensitivity. They do not identify a universal defect in MITC4 or prove local convergence. Neither a nodal force near a point load nor an isolated floor envelope is a design section shear. Compare common physical cuts at faces, brace footprints, offsets, shear-critical stations and away from point singularities. Include coincident torsion, moment and axial action. Revisit stiffness of eccentric connections and the slab flange together. A distributed connection requires actual bearing dimensions. Do not move a critical section solely to clear a check.

## Wall sections and devices

[Weight and stiffness audit](SLAB550_WALL_CHECK.md) · [Input check](../../components/nbc105/slab550_setup.py). At 3,230 m² of plated area, the wall ledger includes 8,954.548 kN steel and has already removed 2,906.142 kN concrete. All seven have 58,982.772 kN of walls including the unplated coupling zones. Mass agrees with the seismic weight basis. The audit of both elastic states shows gross concrete stiffness and an added steel shell. The archived design uses the gross RC share. The source has 3,200 plated panels and 200 unplated opening cells replaced by 100 explicit coupling members. Runtime subdivisions give 3,400 paired concrete and plate panels.

Preserve the two 282 mm RC leaves around the steel. At a centred plate the net RC area per unit width is h − t and its second moment is (h³ − t³)/12. The equivalent linear thickness is 0.618786 m, with modulus reduced to preserve the net membrane rigidity after cracking. This thickness is mathematical. Use physical thickness for geometry and the ledger. The reference calculation in Setup.json reports target RC stiffness separately from the observed section. Do not assign a solid 564 mm section for out-of-plane flexure. Do not scale the total building stiffness by 6%.

The archived nonlinear assembly sends 600 mm to the wall macro-fibres in addition to the plate shell. Update the concrete area, reinforcement ratios at constant bar area and transverse stiffness together. Check the independent out-of-plane modifier in [OpenSees E-SFI-MVLEM-3D](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html). Validate section axial response, bending, shear, cyclic energy, connector force paths and slip before relying on perfect bond. Check the total and individual RC and steel cut forces without counting any plate twice. The P28 connection screen is excluded from P36.

| Layout | CHS at 13 | FVD legs at 13 | CHS at 25 | FVD legs at 25 |
|---|---:|---:|---:|---:|
| M0 | 0 | 0 | 0 | 0 |
| M1 | 20 | 0 | 0 | 0 |
| M2 | 0 | 20 | 0 | 0 |
| M3 | 56 | 0 | 0 | 0 |
| M4 | 36 | 20 | 0 | 0 |
| M5 | 56 | 0 | 56 | 0 |
| M6 | 36 | 20 | 36 | 20 |

Each configuration retains the two column groups (300 at 1100 × 1100 and 150 at 1250 × 1250 mm). Damped layouts omit the structural SHS host elements. The host mass still contributes 332.375 kN for M2/M4 and 664.751 kN for M6. Reconcile this with device and fitting mass before release. The proposed Cd 5200, α 0.4, series stiffness 362,478.461 kN/m legs form 10, 10 and 20 inverted V pairs. Check actual active links, force, velocity, stroke, axial extension of the support and signed work for each motion. The earlier reduced-study device envelopes cannot certify this model.

## Historical 22:35:25 screen and outstanding work

The [archive screen](../../components/nbc105/net550_screen.py) checked the provenance of 343 archived cases. It reports no primary member flags under the archive assumptions. Beam 697 reaches 0.999955 and the largest coupling beam ratio is 0.997336. The historical 30% residual-force sensitivity flags 56 moment locations and 168 beam zones. Its yield-force proxy is not the expected compressive-strength check. The separate IS sensitivity flags 20 wall and 72 coupling rows. Keep the uncapped comparison, Annex B and IS checks distinct. The local short-pier proportion flags affect 100 rows per layout. Fixed openings remain unchanged. These results do not close detailing, joint development, transfer, brace buckling, FVD capacity or connection qualification.

1. Pin input data, gravity and mass ledgers, runtime, shell formulation, wall, steel, plate, reinforcement and recorders to the same export. Capture the actual nonlinear domain. Never refresh the archive from an older or different code tree.
2. Verify the source geometry and net section targets above. Recheck representative transfer bays and the roof for mesh sensitivity. Use actual support and connection dimensions. Require an independent brace pull calculation. Compare the static and modal reaction vectors before combining modes.
3. After setup is reconciled, regenerate gravity, second-order, ESM and scaled MRSM demands and common reinforcement. Check all layouts, including both levels of M5 and M6. Keep the elastic pier histories distinct from a whole-building nonlinear performance check.
4. Before histories, confirm compatible joint constraints, explicit coupling beam actions and rotation histories, plate versus wall forces, unique tags, ground-motion units, damping exclusions, time-step convergence and energy balance. Preserve signed time series. Production histories remain with Claude.

To join existing verification outputs without a solver, run `python -m components.nbc105.slab550_setup ../outputs/Common550_CHS406x20_P36 ../outputs/Slab_Transfer_550`. This writes an audit record only. Corrected exports require fresh checks with their own source hashes.

## Reading the six supplied papers

Page references use the supplied PDF page order. See [bibliography and DOI links](../../LITERATURE/Slab_Beam_OpenSees.md).

- [Bathe and Brezzi](https://doi.org/10.1007/978-94-009-3653-9_46), chapter 46. MITC convergence analysis motivates a benchmark across thickness and element size.
- [Batoz and Ben Tahar](https://doi.org/10.1002/nme.1620181106), pp. 17–18. Check stress and displacement convergence separately.
- [Jiang et al.](https://doi.org/10.1260/1369-4332.17.2.249), pp. 6, 12–13. MITC transverse shear and composite modelling under fire have a different validation domain.
- [Lu et al.](https://doi.org/10.1080/13632469.2017.1297269), pp. 10, 13, 17. Locking in specific problems and ShellNLDKGQ do not establish the behavior of the linear [ShellDKGQ](https://opensees.berkeley.edu/wiki/index.php/ShellDKGQ) here.
- [Feng et al.](https://doi.org/10.3390/buildings11010007), p. 4. Use displacement compatibility and intermediate nodes. Their precast test mesh does not fix the required high-rise mesh.
- [Masoudi and Khajevand](https://doi.org/10.1007/s10518-020-00907-y), pp. 9, 13–14, 29–30. Model offsets explicitly and assess slab participation and flexural overstrength.
