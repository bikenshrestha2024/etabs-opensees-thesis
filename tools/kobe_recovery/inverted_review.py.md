# Inverted V study in the GUI

After [selection](inverted_design.py.md) and [individual demand checks](inverted_demands.py.md), run from One_Metre with the reviewed checkout on PYTHONPATH.

```powershell
python -B -m tools.kobe_recovery.diagonal_view
python -B -m tools.kobe_recovery.inverted_review
python -B -m tools.kobe_recovery.nodal_review
python -B -m tools.kobe_recovery.stress_review Joint_Review/Consistency
```

Open Inverted V sizing from the [monitor](stress_tab.py.md) or [linked review](stress_review.py.md). The [report](inverted_review.py) checks schedule identities and output file digests, and links the [3D model](diagonal_view.py.md) and optional Inverted_Kobe Office files in the same directory. The earlier nodal report keeps the original trial assignments.

The [prescribed subassembly](damped_cut.py.md) at 3–BC follows selected floor motions from rest to 3.60 s. For each refinement compare signed values at matching times where both vector drifts reach 0.30%. Columns 462 and 710 show maximum absolute differences in opening shear. The leg column covers both units. This check isolates time-step sensitivity for imposed motions. Full tower feedback remains untested at this drift.

[Gravity](nodal_phases.py.md) checks 1,408 opening nodes, 4,662 wall nodes and 20,755 total nodes in overlapping groups. [Tower pilots](tower_steps.py.md) cover only three 10 ms increments per assignment. Unchanged means that measured material and element channels were repeatable under same-state reassembly. It does not indicate that every node has a material stress, or that joint, collector and support capacities or conditioning are verified. Hold the fourteen full nonlinear histories until the paired high-drift tower response, mesh, time-step, local damping and load transfer checks are satisfactory.

## Observed refinement in the selected M6 subassembly

| Kobe | Peak vector drift (%) | Delta 462 (kN) | Delta 710 (kN) | Max leg change (kN) | Retries at 0.625 ms |
|---|---:|---:|---:|---:|---:|
| XY | 0.3813 | 3.5553 | 2.1117 | 0.01441 | 0 |
| YX | 0.3153 | 0.2866 | 0.0052 | 0.01313 | 0 |

The comparison uses 1.25 and 0.625 ms. The YX change at 710 was 0.0051 kN for the previous refinement, so it did not decrease monotonically. Peak absolute sampled vertical demand at node 4860 was 494.76 kN in XY and 540.03 kN in YX at the finest step. Peak free-equation force components in the three-step tower pilots were 1.97e-6 and 2.84e-6 kN. No same-state channel change was observed in the recorded preload or pilot checks.
