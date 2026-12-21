# M6 damper attachment forces

[Reader](attachment_path.py) · [Tests](../../tests/test_attachment_path.py) · [Three-phase nodal checks](nodal_phases.py.md) · [Shared inverted V design](inverted_design.py.md) · [Corrected variable-step review](refined_inverted.py.md)

From One_Metre with the reviewed checkout on PYTHONPATH, run the following after the common preload capture and [phase audit](nodal_phases.py). Repeat after corrected Kobe cuts complete.

```powershell
python -B -m tools.kobe_recovery.refined_inverted --common
python -B -m tools.kobe_recovery.attachment_path
```

Open `Joint_Review/Consistency/NodePhases/Attachments.html`. The page links to the preload report, local Kobe comparison and separate CSV files.

| Output | Meaning |
|---|---|
| Attachment_Joints.csv | One row per unique attachment. The six signed equilibrium checks, original load, reaction, material refresh changes and direct element tags belong to this joint. Empty refresh fields mean that channel was unavailable. |
| Attachment_Ends.csv | One row per incident element end with global resisting forces in kN, moments in kN·m, source object, work order, element implementation and section description. |
| Attachment_Cut.csv | Available only after a corrected 7 s run. Three simultaneous vertical balances per available direction, taken at maximum absolute combined apex force on the finest completed grid in that direction. |

## What connects directly

At the two truss levels, 40 lower leg ends occupy 32 unique nodes. Twenty share columns and retained steel diagonals. Twelve share concrete piers, eight of these receive two legs from different bays. All 20 upper joints share the beam and slab. A shared node appears once in the balance. The 52 nodes have 512 incident element ends. The maximum absolute vertical preload balance error was 4.75 × 10⁻¹⁰ kN or less. All link vertical forces were zero at gravity.

For apex 4860 the direct elements are 101021 and 101022 (beam 379), four slab panels and the two inclined links 105009 and 105010. Following beam segments 101021, 101020, 101019 reaches column and brace node 1304. Following 101022, 101023, 101024 reaches pier node 1308. The shortest path is measured in actual beam segments. Slabs, braces, links and diaphragm constraints do not form shortcuts in this search. Parallel paths remain possible and incidence alone supplies no force distribution.

At this apex, signed beam forces sum to −56.61748 kN in Z, the slab contributes +32.67213 kN, and the links contribute zero. The sum recovers −23.94535 kN of applied gravity. Compare the [duplicate live factor finding](m6_joint_trial.py.md) before interpreting historical local runs. The two lower nodes are fixed only in the local diagnostic. Their cut reactions differ from full-building nodal actions.

## Evidence and limits

Read the `InvertedCommon` snapshot with its capture, schedule, native elements and audited third phase. The reader verifies their hashes, joint membership, active tags and element type against the selected schedule and native output. For each node sum each incident resisting vector, subtract the applied load, then subtract the corresponding recorded reaction on constrained coordinates. On free coordinates test the residual itself. Also compare the assembled net with the recorded reactions for all six coordinates. The [phase audit](nodal_phases.py) independently projects slave actions to retained equations.

The [OpenSeesPy eleForce command](https://openseespydoc.readthedocs.io/en/latest/src/eleForce.html) gives resisting force. [Node reactions](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html) depend on which dynamic terms are requested. See the [constraint derivation and sources](nodal_sources.md) and [local action projection](damped_cut.py.md). The section labels trace the checked source material card, the fitted 36 MPa web target and the actual [shared FVD schedule](inverted_design.py.md). The listed web strength applies to the web only. The concrete at a confined boundary requires its own zone assignment. The source axial brace idealization cannot by itself establish buckling or gusset performance.

The attachment check gives force transfer and same-state repeatability at preload. It cannot establish the strength of beams, walls, collectors or anchors. Dynamic results apply only to 3–BC in the prescribed storey 13 cut. Use the same row to combine actions and never add peaks from different times.
