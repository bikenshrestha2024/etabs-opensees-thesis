# Private review of joints, dampers and tower readiness

[Report builder](nodal_review.py) · [3D layouts](diagonal_view.py.md) · [Technical references](nodal_sources.md) · [GUI](stress_tab.py.md)

These findings are for the generated 25-storey research model. M45 means a specified cube strength of 45 MPa. The fitted web response uses a provisional 36 MPa cylinder target, separate from confinement enhancement. Verify the material conversion, reinforcement, anchorage and actual mesh against project evidence. Existing EDB and workbook equivalence remains unverified. There are 32 physical supports and 23 generated transfer stations. The seismic preload uses D + 0.3L with zero roof live contribution, separately from full 1D + 1L.

## Evidence in order

1. [Opening → wall → building](nodal_phases.py.md) covers 1,408, 4,662 and 20,755 nodes including 25 diaphragm masters. These sets overlap. Both crossed and inward parallel preloads passed 74,100 free-equation checks. The [refresh comparison](nodal_refresh.py.md) tracks incident material points and resultants. The comparison yielded zero changes on both preloads and at the final pilot stations. Joint forces are available at 20,730 physical nodes. A continuum stress cannot be assigned at every node. Large diagonal ratios within the RX, RY and RZ coordinates warrant further checks and do not measure the tower condition number.
2. [Local matrices](joint_condition.py.md) at the 462 reversal give spring tangents of 53,491 and 133,670,401 kN/m, with scaled static condition estimates 68,662 and 68,665. The coarse and mid paths see different local stiffness and inertia. The original 643.33 kN change is a difference between trajectories. It is not an unbalanced 643 kN joint force.
3. [Twenty damped cut histories](damped_cut.py.md) through 3.60 s check two openings and the nearby devices. Each starts from gravity. The finer two grids of the selected run had zero retries in both orientations. The increment limit remains 1e-8 and the mixed residual norm limit remains 1e-5. The [force replay](force_replay.py.md) uses the recorded terminal history and checks integration consistency only.
4. [Full tower pilots](tower_steps.py.md) used the selected 40-unit M6 trial and stopped as planned after three 10 ms steps per orientation. Final refresh checks extend to all recorded node channels. The highest free residual components across six committed steps were 3.69e-6 kN and 7.79e-8 kN·m or less. Total elapsed times were about 200 and 196 s including setup and auditing. The pilots establish neither high-drift convergence nor an end date.

### Inward pair at matched stations

| Kobe | Coarse to fine ms | 462 high kN | 710 high kN | Unit high kN |
|---|---|---:|---:|---:|
| XY | 5 → 2.5 | 13.658 | 8.982 | 0.36262 |
| XY | 2.5 → 1.25 | 6.858 | 5.081 | 0.07379 |
| XY | 1.25 → 0.625 | 3.295 | 2.763 | 0.01663 |
| YX | 5 → 2.5 | 0.694 | 0.015 | 0.32136 |
| YX | 2.5 → 1.25 | 0.228 | 0.010 | 0.04740 |
| YX | 1.25 → 0.625 | 0.065 | 0.003 | 0.01393 |

Compare signed histories before taking the largest absolute difference on common times. High means both input vector drifts reach 0.30% or more. The two motions reach 0.3711% and 0.3159%. On all stations the last YX pair differs by 1.836 and 3.237 kN at 462 and 710. The largest all-station device differences are 0.02091 and 0.02472 kN or less for XY and YX. These numbers apply only to this cut, forcing and damping. Sampled apex forces in the [chevron comparison](chevron_screen.py.md) require separate refinement.

## Rebuild and decision

Keep the private One_Metre structure. Produce the verified phases in Joint_Review/Consistency/NodePhases, the selected [whole-bay trials](diagonal_select.py.md), the [beam midpoint trials](chevron_screen.py.md), the cut histories and ForceReplayAll.json. Run from One_Metre with the checkout on PYTHONPATH.

```powershell
python -B -m tools.kobe_recovery.diagonal_view
python -B -m tools.kobe_recovery.nodal_review
python -B -m tools.kobe_recovery.stress_review Joint_Review/Consistency
```

Open the stress review through either linked Studio project or the live monitor. Use **Nodes + FVDs** for tables and **3D layouts** to rotate the candidate bays. Review.html links the underlying private histories. Preserve raw outputs, runtime and driver digests with the research archive. The viewer does not install a solver or modify Studio binaries.

Keep the 14 full Kobe histories conditional on connection checks, material and cyclic calibration, high-frequency damping sensitivity, tower-level refinement at significant demand, and matched checks of roof motion, edge drift, base reactions, work and residuals. Do not infer accuracy from zero retries or carry a short pilot rate over a 40.94 s record.

## Earlier trials

Keep the original parallel and crossed results as comparison cases. Use the [selected inverted V report](inverted_review.py.md) for new schedules, forces, opening shear and tower evidence. The archive links to that report when available.
