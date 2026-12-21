# Node 4860 and the M6 Kobe stiffness check

**Three phases** in the report links the opening, wall and whole-building inventories to the [preload conditioning and energy checks](phase_tangent.py.md). The optional [direct pilot snapshot](phase_pilot.py.md) verifies the two current inventories against those phases, reports every opening and identifies the floor arms with measured histories. Use `--pilot-pair` for that section. The plots at the top remain local and modal comparisons.

[Analysis](interface_review.py) · [Tests](../../tests/test_interface_review.py) · [Desktop monitor](stress_tab.py.md) · [Plot](interface_plot.html) · [FVD selection](inverted_design.py.md)

## What the tower pilot needs to establish

At grid 3–BC on storey 13, inverted V legs 105009 and 105010 run from 1204 and 1208 to the same beam node, 4860. Both carry the common C = 5,200, α = 0.4 and K = 362,478.46 kN/m research settings. A small net action can conceal large opposing components. Compare signed simultaneous values and also retain the separate leg histories. Mechanical connection capacities remain unverified.

| Kobe | Largest gap to original modal action with fixed cut, kN | With moving boundaries, kN | Moving gap time, s | Local drift envelope, % | Change at 4860 on halving step, kN | Change at 462 / 710, kN |
|---|---:|---:|---:|---:|---:|---:|
| XY | 973.33 | 243.85 | 6.34 | 0.6798 | 0.0643 | 3.1473 / 2.7893 |
| YX | 577.78 | 151.20 | 6.48 | 0.5586 | 0.0939 | 1.4541 / 1.3372 |

Compare 701 aligned samples over 0–7 s. The fixed control used 0.3125 ms internally. The moving case used 1.25 ms. These two tests differ in both boundary prescription and internal time grid. The last two columns compare **only** moving cuts, at 2.5 and 1.25 ms, where both drift magnitudes reach 0.30% at the same 2.5 ms sample. That study filter retains 942 XY and 461 YX samples. It has no code acceptance meaning. The movement of the supports accounts for much of the discrepancy. The fine moving cuts had zero measured wall stress change at fixed strain and free force residuals below 0.00001 kN. The force gap is between two different predictions, not the residual of a joint.

The [three-point test](apex_compatibility.py.md) substitutes both vertical foot histories and the apex vertical motion. That explains the sensitivity but cannot validate either predicted displacement. The [independent modal test](interface_ritz.py.md) uses the preload tangent. The first 96 modes capture only 0.362% of the balanced local compliance. Retaining device work patterns repairs static flexibility, while the 138-to-180-vector comparison still changes dynamic forces.

## Conditioning and the new main-branch tools

The [conditioning analysis](condition_trace.py.md) and [transfer and stiffness checks](stiffness_review.py.md) link the installed tools 38 through 43. The equilibrated stiffness matrix remains sensitive. The block solve recovers the original free equations in 46 static tests, with no added restraint, spring or material change. The 75 retained diaphragm coordinates and the other 74,025 equations form different numerical blocks. Their condition estimates cannot replace the full estimate. See R. Kannan, S. Hendry, N. J. Higham and F. Tisseur (2014), [Detecting the causes of ill-conditioning in structural finite element models](https://doi.org/10.1016/j.compstruc.2013.11.014), *Computers & Structures* 133, 79–89 (project L284).

Use the current [native recorder](layout_native.py.md) for tower evidence. The 700-interval verification runs are bounded. A direct run must independently close every original interval and pass the recorded equilibrium, wall, coupling, support, energy and response checks. Review the force and movement of the three work points and the connection details at high drift. Neither a low static residual nor good local refinement qualifies a full record. Keep the 14 M0–M6 Kobe histories on hold until the coupled checks and model review support release.

## Reproduction

Run [the upper arm sensitivity](phase_release.py.md) once against the same captured builder to include both unit-load responses. The report checks the matrix, capture, schedule, arm count and builder identity. Separate the verified original state from the matrix experiment, which changes the connection terms without recomputing gravity.

1. From the private One_Metre directory, use the selected common study, original reference basis, corrected cut, seismic preload and registered research runtime. Follow [interface extraction](interface_shapes.py.md) and [moving cuts](interface_cut.py.md). The repeat group carries the checked-in driver identity. The earlier MotionBoth run has a different source digest and remains separate.
2. Assemble Apex_compatibility, Condition_trace, Stiffness_review and Interface_ritz in Joint_Review/Consistency/NodePhases. Preserve the accompanying SHA256 receipts, mode archive, motion records and output files there. The same model, gravity basis, damping configuration, two solver tolerances and boundary nodes must match across the local cases.
3. Run `python -B -m tools.kobe_recovery.interface_review` to write Interface.json and Interface.html. Inspect **4860 and stiffness** under **Live stress checks**. The HTML remains an offline comparison. The live label reads the latest accepted common knot separately. Double-click a pilot for its raw histories.

The engineering review uses the available model records. Source EDB equivalence and as-built capacities still need independent confirmation.
# Terminal node and tangent snapshot

Append `--terminal-run <bounded M6 case folder>` for each completed control
or released case to include it in the existing **4860 and stiffness** GUI.
The reader checks the model, schedule, preload, accepted clock and each
terminal file hash. It uses the opening, wall and building node sets in
that order and matches their equation counts to the terminal matrix.
Each row links the node CSV and shows its drift, measured stress changes,
scaled condition estimate and strain-energy screen. See
[terminal recorder](nodal_refresh.py.md) and [fresh release sensitivity](phase_release.py.md).

Use `--release-pair <Adaptive_350_ReleasedUpperArm/Cube>` for the higher-drift pilot snapshot. It reads each orientation independently and verifies the accepted clock, opening identities, wall and joint repeatability and dynamic equations. It reports simultaneous recorded upper-arm actions at the peak absolute vertical force for 463 and 474. Use `--terminal-run` for each finished case to add full-node terminal stress and tangent evidence, including arms 462 and 710.

The paired prefix check binds the sources that generate the dynamic histories.
It retains separate fingerprints for the matrix utility used during each
terminal export. A change to the standalone launcher 38 diagnostics cannot
change an already accepted transient prefix.
