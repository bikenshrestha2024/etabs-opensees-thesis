# Corner equilibrium sensitivity

From private One_Metre run `python path/to/m6_corner_balance.py tight 1 1`. The arguments select the convergence test (reference, tight or force), number of subdivisions per recorded interval (1 or 2) and a fresh attempt number. This uses the [slab patch replay](m6_corner_trial.py.md) at the XY wall junction. The displacement tolerances are 1e−8 and 1e−10. The force trial uses a mixed residual norm of 1e−4, used for sensitivity only. No building settings change.

The probe reads concrete stresses at the four integration points of element 106138, layers 1, 4 and 7, after the solver returns and again after assembling reactions. Both readings follow commitment. Agreement cannot exclude a change during commitment. In particular the OpenSees [FSAM implementation](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/nD/FSAM.cpp#L886-L1108) can update its crack state there. Compare the recorded terminal norm and the recomputed free forces in kN.

## Controlled substitutions

Use `tight 1 1 --control singleDamage` to change only the core layer of 106138. Compare with `singleElastic` (diagnostic only) and `allDamage` (all 80 boundary cores in the two-storey cut). Each uses the same geometry, wall weight, cover, explicit steel and floor prescription. The nonlinear control uses [PlasticDamageConcretePlaneStress](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html) with the original wall elastic properties, reference tensile strength and positive confined compressive strength magnitude. It has no fitted post-peak or cyclic equivalence to the original ConcreteCM law.

The tight 1e−10 test at the original intervals gave 81.7998 kN UY imbalance at node 4080 at 2.59 s. A change of only 106138 reduced that channel below 1e−9 kN, while another free force was 40.7464 kN. The allDamage control reached 2.8015625 s with no retries in two fresh processes and also with two substeps per interval. Peak free force was below 6e−11 kN. Peak absolute wall 16 contribution at 4080 in Y increased from 442.36 to 500.68 kN. With twice the temporal resolution it was 501.13 kN. This local test isolates sensitivity to the wall formulation. Use it as a convergence study, not a calibrated replacement. Other nonlinear materials and the two-storey boundary conditions can still affect results.

When splitting the original intervals, the tight native control met its retry limit at 2.435 s. The singleDamage split run stopped at 2.445 s. Neither proved full-history convergence.
