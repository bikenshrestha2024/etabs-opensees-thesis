# Level800 Fe550 frame checks

The source for this package is Level800/U800, M0 through M6, with 800 × 1,000 mm beams and 1,300 mm square columns. Every model must use receiver elevations of 2.910 m for the side and 2.455 m for the head. The input test checks each model hash, frame dimensions, model weight, configuration values, receiver nodal loads, mass register and node elevations. A successful input test establishes consistency with the supplied register. It cannot qualify the connection stiffness or the hardware.

## Reproduction

Run from the repository with assertions enabled. Run recheck.py only when the seven layouts have their signed folders, 49 per layout. No signed case results are fabricated. The input tests and optional synthetic regression do not produce design records.

```powershell
$py = 'D:/condaenvs/etabs_env312/python.exe'
$frame = '../outputs/Level800/Frame'
$env:OPENBLAS_NUM_THREADS = '1'
& $py -B "$frame/test_frame.py" --inputs
& $py -B "$frame/test_frame.py" --integration
& $py -B -u "$frame/recheck.py"
& $py -B "$frame/verify.py"
```

The main command gathers the signed actions and repeats the 25% isolated frame check. It writes only to this Frame directory. Sources.csv records model and configuration hashes, action digests and quarter_sha256. Each M0_quarter.npz through M6_quarter.npz file holds the layout model hash, 16 isolated frame case names, and matching frame_g and frame_e arrays in the original member-action order. Array dimensions are case, member, end and component. Eight conventional quarter-frame cases precede eight swayed-frame cases. Demand.json stores 750 span envelopes. Recheck.json stores the selected schedule, strength and joint results. The verification command also runs at the end of the main check. It reconstructs the supplied bar capacities using the project section kernel, checks 1,786 beam zones and 450 columns, verifies projected width for 900 joint directions, and generates Result.csv plus the member and routing tables. A completed run can report failures.

## Interpretation

* The seven layouts share physically aligned member schedules. M45 and Fe550 apply throughout the frame. The design keeps 1.05 on beam moment and shear, 1.4 on sway, the 2.75 adjacency factor, 0.30 residual brace share and a 4 MPa shear stress limit. Shear steel credit is capped at 415 MPa. The adopted column reinforcement ceiling is 4%. Capacity gravity follows D + 0.5L. No response histories are run here.
* For 800 mm beam width the bar band is 718 mm between the two 41 mm allowances. The torque contribution to shear in kN is 1.6 |T| / 0.800, with T in kNm. The concurrent equivalent moment contribution is |T| × (1 + 1,000/800) / 1.7. The stress limit requires d in mm of at least equivalent shear in kN divided by 3.20. The calculation uses the lower effective depth of the two tension faces.
* Bflags in Result.csv measures the support-specific branch. The unbalanced apex load is split by the two opposing lever arms. Maximum simple gravity is added at both ends and the middle retains the larger reaction. This idealization depends on the assumed transfer path. The separate max_pull_flags quantity applies the larger reaction at both ends. Both retain the maximum of applicable pull, elastic shear and provided-strength sway plus gravity.
* The hinge spans are 4.70 m between column faces and 5.05 m to a wall return. The idealized column-face to wall-axis brace equilibrium length is 5.35 m. CriticalDepth.csv carries all zones and both branches. Minimum required depth uses demand moments as a lower bound for achievable end strengths. Scheduled required depth uses provided resistances. The 955 mm indicator assumes a 25 mm cover, a 10 mm link and one Ø20 row. Exceeding 1,000 mm is infeasible even before deducting cover.
* The search matches opposing bars and checks vertical projections against the column bars immediately above and below. Where no shear-feasible route is found, the diagnostic menu keeps candidates with low preliminary excess, oversupply and cost. Failure counts describe the resulting schedule. They do not establish a global optimum. The 25 mm spacing target is reported separately from overlap.
* WallEnds.csv holds 500 wall faces pending anchorage design. A continuous centered 36 mm plate allows at most 282 mm to the near face before clearances. No plate penetration is assumed. The exterior-column hook formula is a dimensional comparison only. All actual three-dimensional transitions, bends, curtailments, ties, splices, interference with hardware and coupling cages, and material certification remain separate checks.

## Sensitivities only

The main command evaluates each D cage against its complete signed action tuples. ColumnSizing.csv and ColumnSizingCoordinates.csv compare 1,300 mm, 1,350 mm with 48Ø40 + 12Ø36, and 1,400 mm with 60Ø40, each within the 4% limit. The proportional reduction applies to the complete concurrent axial force and biaxial moments. ColumnSensitivity.csv separately tests 52Ø40 + 8Ø36 above 4% under a 4.4% comparison ceiling. None of these interaction-only variants qualifies column links, receivers, seams, joints or the global model.

To search deeper beams after recheck.py, the optional commands below retain the frozen force set and reselect bars. The default uses 1,300 mm columns and the conservative branch in 25 mm steps. The optional 1,350 mm variant updates the two hinge lengths to 4.650 and 5.025 m and changes the brace lever arms. The torque increment uses the maximum zone torque. Each search stops at the first complete menu. Partial results exclude unassigned spans and cannot demonstrate an overall pass.

```powershell
& $py -B -u "$frame/sizing.py"
& $py -B -u "$frame/sizing.py" --column-mm 1350
& $py -B -u "$frame/sizing.py" --column-mm 1350 --support
```

The sizing exercise leaves self-weight, stiffness, station locations and analyzed forces unchanged. Any adopted change requires a new model, analysis and coordinated detailing.
