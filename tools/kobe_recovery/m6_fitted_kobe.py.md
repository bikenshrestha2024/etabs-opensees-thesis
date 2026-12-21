# Paired M6 Kobe research runs

The equilibrium guard requires unambiguous equation ownership as well as complete classification and successful node queries. The [three-phase pilot reader](phase_pilot.py.md) checks all three counters for earlier recorded workers, whose running code remains fixed.

Run the [native worker](m6_fitted_kobe.py) in the private One_Metre analysis directory, one interpreter per axis. Use the same pinned OpenSeesPy runtime and KOBE_WORKER_REPO setup as the [shared-node pilot](m6_direct_trial.py.md). Set PYTHONPATH to the reviewed checkout before starting the process. The driver needs the original model, motion, gravity and demand receipts.

```powershell
python -B -m tools.kobe_recovery.m6_fitted_kobe XY --check
python -B -m tools.kobe_recovery.m6_fitted_kobe YX --check
python -B -m tools.kobe_recovery.m6_fitted_kobe XY
python -B -m tools.kobe_recovery.m6_fitted_kobe YX
```

## Interpretation

The specified **M45 means 45 MPa unconfined cube strength**. See the [material basis](m6_cube_wall.py.md) and [assembly checks](m6_fitted_sections.py.md). The primary runs adopt an assumed 36 MPa cylinder basis throughout the wall, retaining the seven confined targets. The former 45 MPa web trials stopped at 1.22 s XY and 1.20 s YX. They are partial sensitivity data. Replacing the web law alone does not establish full structural equivalence or the true strength of the building.

| Folder under Fitted_Kobe | Flag | Nominal step | Initial solution method | Mixed norm limit |
| --- | --- | --- | --- | --- |
| Cube | default | 10 ms | ModifiedNewton | 0.01 |
| CubeHalf | --reference | 5 ms | Newton | 0.001 |
| Primary | --sensitivity45 | 10 ms | ModifiedNewton | 0.01 |
| Half | --sensitivity45 --reference | 5 ms | Newton | 0.001 |

The 5 ms control is an independent run from gravity. It varies both the algorithm and tolerance alongside step size. It is a stricter numerical comparison, unsuitable for isolating a single parameter. An existing output or attempt ledger blocks reuse. The worker never resumes from a CSV or replaces an archived solver. A new domain is necessary if material history changes.

## Checks and cost

The paired target is 40.94 s with 4,094 original intervals per case. The baseline geometry retains the audited 14,800 ShellDKGQ slab cells, 4,250 layered ShellMITC4 wall cells, 100 shared-node openings, 32 physical foundations, 23 shared transfer stations and 40 devices. The full gravity, seismic preload and gravity-only cases retain their different purposes.

[OpenSees, Modified Newton](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/ModifiedNewton.html) reuses the step tangent to limit repeated factorization. Reuse can cost iterations, especially around a change of stiffness. On failure the pinned integrator retains Newton and its subdivision and rollback logic. The 12-iteration cap, seven subdivision levels and numerical tolerances are study choices. Every attempted native solve uses [OpenSees, NormDispAndUnbalance, §3.2.4.8](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispAndUnbalance.html) with zero print flag and displacement norm limit 1e-8. The outer driver still names its original displacement hook in its logs. Use the axis attempts CSV and Trial.json for the actual two criteria. The mixed norm combines forces and moments and has no single force unit. The additional assembled right-hand-side check relies on the solver vector. It cannot replace an independent committed member-action sum.

The [joint test](m6_joint_equilibrium.py.md) separately reconstructs loads, lever arms and moments in a 186-element local model. The 0.06% fitted 45 MPa control using the tower's iteration settings exhausted retries, while local Krylov controls with a larger iteration budget reached the endpoint. The cube-grade results therefore report the algorithm and grid for every cycle. See D. Naish, A. Fry, R. Klemencic and J. Wallace (2013), [Reinforced Concrete Coupling Beams—Part II: Modeling](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?ID=51686161&m=details), ACI Structural Journal 110(6), 1067–1076, [doi:10.14359/51686161](https://doi.org/10.14359/51686161). The research motivates sensitivity to aspect ratio and reinforcement. It does not supply verified properties for these openings. The actual detailing and cyclic calibration remain open.

Two workers for eight hours daily over seven days allow 403,200 worker seconds or 7.03 seconds per 10 ms across fourteen cases, excluding setup. At ten days this rises to 10.05 seconds. Compare the accepted analysis clock to elapsed integration time, including rejections, diagnostics and recording. Early motion gives no bound on the cost of later reversals. A mesh detail check alone cannot support a completion promise.

## Before extending to M0–M5

Use [layout-specific gravity and modal inputs](m6_shared_modal.py.md). Their CQC force envelopes enter the coupling springs. Each layout needs matching source and material hashes, truss inventory, sizing and 0, 20 or 40 device rollback and recorder tags. The pinned nonlinear worker is restricted to M6. Replacing its labels or copying its hinge demands would silently change the study. Compare matched XY and YX histories to a refined run including shear, deformation, energy and joint balance before generalizing. No unverified layout is queued for nonlinear execution. The [screening comparison](layout_report.py.md) remains a different experiment.
