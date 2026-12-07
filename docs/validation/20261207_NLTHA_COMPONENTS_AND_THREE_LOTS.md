# Conventional, FVD and BRB NLTHA comparison

## Literature and source identity

Both Markdown converter reports reconcile to the local originals by SHA-256. The root report has 47 conversions and the second report has 14. The outputs cover 54 distinct input digests. Six groups repeat the same original and produced identical Markdown. The converted coverage leaves 11 source digests without a Markdown copy, including L032, L045 and L073. The root report identifies blank L009/L060 OCR pages and warnings about cached spreadsheet values. The source catalog remains the authority for publication versions and reading scope. [Supplied original file inventory](20261207_SUPPLIED_LITERATURE_FILE_INVENTORY.md) · [Material provenance review](20261207_COMPONENT_LITERATURE_INTEGRATION.md)

| Component | Supporting source and use for comparison | Project evidence still needed |
|---|---|---|
| RC beams | L006 Appendix B.3 wall-specimen concrete peak and web steel supply the research transfer into fiber sections. L015 §§5.1, 5.3 and 6.2–6.3 are benchmarks for coupling beams and connected walls. Capture concurrent local shear, end moments, axial force, and matching section force/deformation. | Actual bar schedules, concrete calibration and local shear/failure basis. |
| RC columns | The same L006 material basis applies to unconfined research fibers. L031/L032, L060 and L062–L064 support separate confinement or cyclic comparison. Use L077/L078 to check supplemental bar and detailing rules. Capture biaxial moment, shear and axial force with the section deformation vector. | Verified core and cover, axial load, reinforcement and confinement details. |
| Conventional outrigger braces | L042 §§2 and 4 and Tables 1 and 5 show RC-core/steel-outrigger load paths. The L034 OR1 model supports a system-level comparison. L053 Figure 4.11 is a complete round-pipe cyclic benchmark and L090 Table 1 describes rectangular-HSS materials and fatigue. Capture axial force versus displacement along the actual member. | ETABS source group and core-to-perimeter connections for `CO`, SHS grade and cyclic properties, effective length and gussets. |
| Belt-truss braces | Use L042 load-path discussion for the perimeter belt. Track each sourced `BT` segment's axial history and compare its concurrent demands with the connected columns. | ETABS group and perimeter connectivity at the belt level. |
| Cap-truss braces | Use L042 as system context. Follow the actual roof-level `CT` source mapping and track the axial histories and transfer. | Drawings or ETABS IDs distinguishing cap diagonals from other roof braces and chords. |
| RC walls | Use L006 Appendix B.3 as one research material card and L007 as the E-SFI-MVLEM-3D formulation. L015, L016, L094 and L107 supply distinct benchmarks. Compare panel resultant and deformation histories and review the mapped openings. | Project boundary reinforcement, coupling beam details, axial forces and a verified common cut for aggregated pier/core resultants. |
| FVD | Lot 2 keeps nonreplaced beams, columns, braces and walls on the same basis. L011 Table 6 gives the Taylor 17170 damper/extender reference. Compare signed force-displacement, force-velocity, stroke, and device work. | Reviewed replacement IDs, project-calibrated link and series connection values, weight and deformation limits. |
| BRB | Lot 3 records its own replacement locations. Matching Lot 2 locations supports a controlled device comparison. L012 Tables 4–5 give the numerical Steel02 case. Capture axial force/displacement, native core strain and fatigue only when the implemented yielding segment and material support them. | Actual core/connection dimensions, qualification and applicable cyclic or fatigue data. |

The exact third-storey steel export places 56 generic braces on each of storeys 3 and 25. All 112 are marked ordinary/unresolved in the source role review, so the research run can capture generic SHS histories. It cannot label them CO, BT or CT until the ETABS object-role mapping is supplied. The assembled model uses 3,300 beam segments, 450 column segments and 3,400 wall panels. The 350 × 350 × 16 SHS research trusses use nominal steel and an axial law. The geometry check corroborated 100 wall opening declarations. It does not close material or native load-transfer verification.

## Execution order and evidence

1. Run the conventional steel case with simultaneous Kobe components in both XY and YX. The first 0.100 s trial is a numerical and recording check. For comparison, both orientations must reach the verified 40.940 s duration. The earlier full run preserved 531 finite XY samples through 2.62125 s and saved no YX result. Its solver process had exited with no terminal cause in the log. A fresh run starts at zero because the CSV stores responses rather than the committed solver state.
2. Run the reviewed FVD and BRB replacements as distinct cases using the same source geometry, mass, foundation, record pair, scaling, limit state and equivalent analysis settings. Compare numeric full-record results by orientation. Use identical replacement locations to isolate the device-type effect. A partial-FVD versus all-BRB comparison changes placement or coverage as well as the device technology. Preserve the actual locations and law in either comparison.
3. Use the summary table for global peaks and the `--table envelopes` option for signed extrema at matching source locations. Use the accepted histories and synchronized curves to interpret individual cases. Peak channels can occur at different times. For a coincident demand, read all desired components from the same time and matching source cut. Independently review numerical duration, coverage and project qualification.

[Component channels and units](../source/components/nonlinear_time_history/component_response.py.md) · [Three-lot comparison command](../source/components/nonlinear_time_history/lot_comparison.py.md) · [PEER 2008/08](https://peer.berkeley.edu/publications/2008-08) · [Systematic outrigger review L042](https://doi.org/10.1155/2020/2589735) · [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

## Native recorder trial

The new component recorder ran on the exact conventional Kobe ULS research source with simultaneous matched XY and YX orientations. Each reached 0.100 s with 21 accepted states including frozen gravity. Each recorded 84 synchronized component states (beam, column, generic SHS brace and wall panel) and 150 directional storey extrema. The inspected wall returned all 24 native global force components. Beam and column shear and moment channels were finite. The force-displacement figures were generated from the saved responses and checked in both orientations.

| Orientation | Absolute peak roof X / Y (mm) | Absolute peak base shear X / Y (kN) |
|---|---:|---:|
| XY | 0.264 / 0.105 | 702.9 / 226.1 |
| YX | 0.105 / 0.265 | 278.9 / 569.9 |

This trial exercises the recorder only over the first 0.100 s. The saved direct-run status classifies it as truncated. The trial contains no FVD or BRB replacements and does not close project calibration or full-record comparison requirements.
