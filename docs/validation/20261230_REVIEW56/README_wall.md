# M50 wall with a continuous central plate

**The saved RC forces still exceed the capacity of a 600 mm wall.** Strengthening the two mesh curtains meets the horizontal steel demand up to the M50 stress ceiling. It cannot raise that ceiling. A thicker continuous plate improves composite strength while displacing concrete. The numerical option below depends on a substantial change in load sharing. The reported redistribution is an equilibrium example. Only a revised analysis can determine whether it occurs.

## Candidate geometry

All dimensions are in mm. The plate remains on the centreline at every storey. Both sides have the same geometry. Use M50, Fe550 reinforcement, and a conservative project limit of 415 MPa for transverse steel in shear and confinement. The plate uses 345 MPa yield with a separate 335 MPa sensitivity.

| Storey | Plate | Concrete per side | Vertical web per face | Horizontal per face | Vertical bars at each end of 2 / 4 / 6 m pier |
|---|---:|---:|---|---|---|
| 1 | 160 | 220 | Ø22 at 54.55 | Ø25 at 75 | 16 / 32 / 48 Ø22 |
| 2 | 125 | 237.5 | Ø22 at 54.55 | Ø25 at 75 | 16 / 32 / 48 Ø22 |
| 3 | 90 | 255 | Ø25 at 75 | Ø25 at 75 | 16 / 32 / 48 Ø25 |
| 4 | 70 | 265 | Ø25 at 75 | Ø25 at 75 | 16 / 32 / 48 Ø25 |
| 5 | 65 | 267.5 | Ø25 at 75 | Ø25 at 75 | 16 / 32 / 48 Ø25 |
| 6–15 | 55 | 272.5 | Ø25 at 75 | Ø25 at 75 | 16 / 32 / 48 Ø25 |
| 16–25 | 36 | 282 | Ø25 at 75 | Ø25 at 75 | 16 / 32 / 48 Ø25 |

Each end occupies 0.2 of the length. The listed end bars replace the web verticals in that zone. The lower vertical spacing is evenly distributed across the remaining 60% and provides 13,938 mm²/m across two faces, compared with 13,090 for Ø25 at 75. Horizontal bars sit outermost, with 40 clear cover. Independent rectangular Ø16 links at 45 pitch begin 65 from the face and end 40 from the plate. The 2 / 4 / 6 m piers use 2 / 4 / 6 groups of four bars **per side at each end**. Each link is 145 wide with depth equal to leaf thickness less 105. No link penetrates the plate.

Minimum calculated clear gap is 29 with assumed 20 aggregate and the larger of 25 or one bar diameter as target. The maximum required-to-provided link area ratio is 0.97919. The check uses the overall rectangular core of each concrete side, including the gaps between groups. The 96 hook tail passes a projection check only. The S1 web has 83 available between two 25 clearances. That passage ends at the jamb. Bends, continuity at changes of thickness, end anchorage, physical fit of coupling steel and opening reinforcement remain open.

The nominal gross wall passes the 300 coupled-wall thickness benchmark. **An isolated 2 m pier has L/t = 3.33 against the minimum 4 for a special wall.** Treating that pier as part of a larger coupled wall needs justification. Neither RC leaf is credited as a separate qualifying special wall. The longitudinal diameter comparison also checks one-tenth of the leaf thickness as a stricter sensitivity to the meaning of the wall part.

## Ratio comparison at simultaneous saved actions

| Check | M50 and revised bars, 55 / 36 plate | M50 and revised plate | Revised under adverse actions including gravity |
|---|---:|---:|---:|
| Plate at saved plate forces | 1.64333 | 0.58474 | 0.66070 |
| RC shear at saved RC forces | 1.56234 | 1.79258 | 1.88221 |
| RC axial and moment at saved RC forces | 1.29224 | 1.48157 | 1.57896 |
| RC compressed end at saved RC forces | 1.94542 | 2.23519 | 2.38017 |
| Compatible composite axial and moment with shear | 1.24440 | 0.68020 | 0.73562 |
| Composite compressed end | 1.76859 | 0.90058 | 0.97506 |

The earlier plate column uses the proposed mesh and M50. The plate reference also reproduces all 25 Review 52 storey peaks. Under the revised geometry the unchanged RC forces exceed the shear, axial–moment and end checks in 366, 116 and 307 of 3,375 cut-window rows. One pier can occur in several flagged rows.

The maximum RC shear **ratio** occurs at S2, M2 Loma Prieta XY at 8.365 s, pier X12_Z4-6.5_X10-14. The saved −11,945.35 kN needs 851.48 net width over 4 m, equivalent to 7.170 m length at 475 net width, holding demand fixed. The greatest width requirement is a different event. M3 Loma Prieta XY S6 at 9.6475 s reaches +12,060.35 kN over 4 m, requiring 859.67 net width. Neither width fits inside 600 even without a plate.

The adverse composite end governs in M5 L5R40 Kocaeli YX at 4.35 s on S2. The adverse compatible axial–moment ratio peaks in M5 L5R40 Kocaeli XY at 4.1725 s on S4. These are recorded model identities. The new schedule has no matched nonlinear response.

### Equilibrium example and limits

1. The reader verifies the nine signed histories, terminal receipts, input identities, clocks and Review 54 digests. There are 23,972 stored instants including the initial rows and 375 cuts each, or 8,989,500 simultaneous observations. Closure of all six recorded components is checked state by state. Positive axial load denotes compression. Out-of-plane forces and torsion are recorded as diagnostics only.
2. The full-section comparison uses total actions once, including links. It charges all in-plane shear to the plate and adds no RC shear resistance. Plate axial stress is limited to √[(0.90Fy)² − 3τ²], rounded down in 5 MPa steps for section integration. A plane-section strain diagram gives concrete, longitudinal bar and plate stresses. Concrete excludes the plate and the displaced area of the bars. The radial axial–moment interpolation uses 240 strips and checks the governing state with 480. The greatest change was below 0.00062. The separate end compression comparison uses 0.2N + |M|/(0.8L) with consistent units, against 0.4fck on concrete less bars, 0.67fy on bars and the reduced normal resistance of the end fifth of the plate.
3. For the split comparison the link actions remain fixed at the applicable load factor. RC capacity is 0.62√50 × 0.8L × net thickness. The two horizontal curtains alone reach at least 8.38 MPa equivalent at 415 MPa credit, above the 4.384 MPa ceiling. The absolute minimum shear shift to reach that ceiling is max(0, |Vrc| − Vcap). At the S2 peak this is 5,281.58 kN. Limiting RC to 98% instead shifts 5,414.86 kN. Signed RC and plate forces become −6,530.50 and −7,170.17 kN, with zero link force and −13,700.67 kN total at that instant.
4. Each panel end has the signed comparison force 0.2N ± M/(0.8L), excluding links. The corresponding RC compression and tension bounds are the short-column comparison above and 0.87fyAs, respectively. The plate can carry either sign within its concurrent shear-reduced end resistance. At each end, choose the closest RC force to the saved value inside both 98% bounds and give the remainder to the plate. Reconstruct N and M by sum and difference, then independently recheck RC interaction, construction-joint steel and plate shear and plastic interaction. The residual in V, N or M was under 1.5 × 10⁻¹⁰ in kN or kN·m. The sample records in WallChecks56 give the RC average end force per net area and corresponding plate stress at a common state. RC average stress includes bars and does not represent local concrete stress.
5. Under adverse loading, the projected split reaches 0.93290 for RC interaction, 0.58747 for plate interaction and 0.33095 for the construction-joint comparison across both adverse cases. The 0.98 limit on both ends and RC shear is imposed by the projection. Peak shifts under the gravity sensitivity reach 6,012.12 kN shear, 33,902.85 kN axial and 30,978.61 kN·m moment at potentially different states. This calculation conserves signed actions at each cut. It does not enforce longitudinal transfer between adjacent cuts, constitutive compatibility of the chosen split, cyclic degradation or full bond in the building. The plane-section capacity curve is a separate comparison.
6. CSV prefixes distinguish base forces, stress with 5% higher actions and 335 MPa plate, and load with the same changes plus 1.5 times the estimated gravity increment. The load case charges that increment to RC before redistribution. Using full prismatic lengths and the difference between 77 and 25 kN/m³ gives 2,998.88 kN more plate weight across the building. A further 7,618.67 kN allowance counts all proposed vertical, horizontal and link steel without crediting bars already present. These are sensitivity assumptions. The actual response needs updated mass, stiffness and gravity.

### Larger bar alternatives

With Ø25 at 75 in both directions throughout, the adverse S1 / S2 compatible ratios are 0.70607 / 0.66604 and end ratios 0.95063 / 0.94700. Gross and net wall widths permit Ø25 by diameter, but S1 and S2 leaf limits are 22 and 23.75. The net end reinforcement rises to 4.46% and 4.13%, above the practical 4% guideline. The selected arrangement stays at 3.20–3.85% net.

WallDiameters56 compares Ø25, Ø28, Ø32, Ø36 and Ø40 at 75 in each direction with the existing number of end bars and a fixed 145 link width. At S1 Ø28 leaves 24 clear at the end and needs 28. Ø32 and larger exceed 6% on net RC at S1. Ø36 and Ø40 exceed 6% even on gross area throughout. Ø40 leaves only 35 clear in the web. These are geometry comparisons for the stated layout. Larger bars cannot cure the concrete shear ceiling.

## Separate steel-link jamb sensitivity

WallPortal56 covers **one** alternate X-pier schedule. Only the six X piers per floor change. The three Y piers retain the first proposal. The X plate is 160 on S1–3, 140 on S4–5, 125 on S6–10, 115 on S11–14, 100 on S15–18 and 85 on S19–25. X vertical bars use the Ø22 arrangement through S14 and the Ø25 arrangement above. The two Ø25 horizontal curtains at 75 and the end links are unchanged. WallPortalCages56 lists the dimensions. The 29 clear and 0.97919 confinement ratio remain governing. The 2 m pier classification and fit at jambs remain open.

The 1,800 deep steel-link end panel is a geometry proposal. The archived 1,500 deep link, elevations, spans, forces and cut locations remain fixed for this sensitivity. Plate weight increases 7,706.50 kN relative to 55 / 36, or 4,707.62 above the first proposal. The extra gravity sensitivity counts a further 7,484.31 kN for the full revised wall reinforcement. Changes in link weight, wall openings, pier stiffness and actual interaction with the steel link require a matched response.

| Portal quantity | Ratio or action |
|---|---:|
| Compatible axial–moment resistance at simultaneous shear | 0.66569 base, 0.72031 adverse |
| Full-section end compression | 0.89914 base, 0.98123 adverse |
| Frozen RC shear / axial–moment / end | 1.93517 / 1.48157 / 2.23519 |
| Frozen flagged rows in the same order | 532 / 138 / 406 |
| Minimum shear shift at M2 S2 | 5,772.60 kN base, 6,369.86 kN adverse |
| Shift to retain 2% at the same cut | 5,896.05 kN base, 6,493.32 kN adverse |
| Adverse projected RC interaction / plate interaction | 0.91088 / 0.53642 |
| Adverse projected plate end | 0.97625 |

M0 Loma Prieta XY controls the S1 compressed end at 8.4675 s and the S1 compatible interaction on a different pier at 8.5000 s. The full-section end check counts all actions. The projection treats links separately, with a 0.98 target for component ends only. The thicker X plate increases required RC shear transfer and raises the adverse end ratio relative to the first proposal. The new end panel has no matched analysis.

The first row of WallPortal56 is the aggregate. Axis, window and storey rows below it group the same observations. Weight on each window row describes the whole building and must only be counted once. Append `--portal` to the replay command to select these two CSVs independently.

## Evidence and replay

[NBC 105:2025 Annex A §§2, 4.3, 5.1–5.9](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) supplies the RC and confinement benchmarks. Fe550 assumes qualifying thermomechanically treated steel with the specified elongation and strength ratio. The [project RC section laws](../../../components/nbc105/rc_section_design.py) supply the concrete and bar diagrams. [AISC 341-22 §H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) informs the restrained steel comparison 0.9 × 0.6 Fy Asp. Its stability and surrounding-member requirements are not verified here. The end split and 98% targets are analytical sensitivities.

The six CSVs give the nine windows, 25 levels, 75 cages, 375 diameter combinations, four lower-storey variants and 3,375 cut checks. From the repository use `python -B docs/validation/20261230_REVIEW56/wall56.py ../outputs/Study56/Review --verify` with the project environment and original closed records. This compares every cell without modifying the outputs. Omit the switch only for a new directory. The script refuses overwrites and uses the single-threaded, idle-priority Review 55 reader.
