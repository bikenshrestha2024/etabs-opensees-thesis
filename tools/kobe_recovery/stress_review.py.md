# Offline stress review

The [direct pilot review](phase_pilot.py.md) supplies `through` to restrict both wall and coupling files to the same committed clock while workers append later rows. The default still compares entire histories. Missing steps, duplicate samples within the requested interval and mismatched scans stop the review.

Run the [report writer](stress_review.py) with the private consistency directory as its only argument. It reads the [registered pairs](sequence_inputs.py.md) in the checkout and existing results. It does not start a solver.

```powershell
python -B -m tools.kobe_recovery.stress_review Joint_Review/Consistency
```

`publish(root)` replaces only `Review.html` through a temporary file. Keep it beside `Patch`, `Window`, `Core`, `ReferencePoint`, `RepairedReaction`, `ReversalScan10` and `ReversalScan25`. All evidence links are relative. Regenerate the page after new results arrive. Do not publish the private tree.

Publish the opening comparison at `Reversal/Review.html` before regenerating this page. Both Studio editions then reach **Opening 462** through **Stress checks**. The link appears only when the local report is nonempty and its path has no redirection. The [desktop monitor](stress_tab.py.md) detects the same file every five seconds and displays paired local Kobe stations before final reports arrive. Its first table uses prescribed M6 storey 13 drift. Earlier tower pilots cover a separate short prefix with the full assembly.

The same local file checks control **Nodes + FVDs**. Generate `NodePhases/Review.html` first, then republish this page. The displayed counts reflect the Audit and Selected preload receipts at publication. See the [desktop guide](stress_tab.py.md) for phase coverage and the [view tests](../../tests/test_nodal_view.py) for missing pages and overlapping groups.

The [two local diagnostics](sequence_probe.py.md) supply patch and joint summaries. For each [isolated core](core_probe.py), the writer also checks the node inventory, gravity row, four matched sample times and all wall and coupling CSV maxima. A row with a missing or failed case is excluded from that scope's count. The review requires exactly unchanged values to display a clean row. Coupling forces and moments use kN and kN·m. A wall stress belongs to a shell integration point and layer. The node map identifies its incident joints.

The reference and research replays require matching source and history hashes. The two [high-drift replays](m6_joint_inertia.py.md) require matching response and scan hashes and aligned clocks. Compare the signed shear at common time 0.40 s separately from each run's maximum cut force. A clean refresh checks one committed state. Different time grids can still produce different histories.

Run [the report tests](../../tests/test_stress_review.py) with `M6_SEQUENCE_RESULTS` set to the private directory for the local evidence check. Leave it unset for synthetic tests only.

The shared page also reads bounded full tower receipts and the [opening stiffness diagnostic](m6_hinge_replay.py.md) when present. See [live monitor](stress_tab.py.md). The [OpenSeesPy Hysteretic description, §4.14.3.5](https://openseespydoc.readthedocs.io/en/latest/src/Hysteretic.html) distinguishes backbone points, pinching, damage and unloading stiffness. The chosen stiffness factors are numerical controls. The replay provides no experimental validation of the spring. The diagnostic holds the two observed slip paths fixed and does not re-equilibrate the tower.

The [opening 462 review](reversal_review.py.md) compares time grids and independent replays for the high-drift local study. The viewer links to it only after publication. Existing core and short joint controls continue to require exact equality.

The [inverted V results](inverted_review.py.md) appear when the private study has its own Inverted.html. The earlier nodal report retains its original data. The linked Studio projects use the same local review page.
