# What the M6 wall tests can establish

## Why similar storeys respond differently

The original YX building **advanced through 2.90 s**. The isolated east pier stopping near 1.9 s is a different calculation. Every isolated cut clamps the lower edge, applies a storey compression estimate, and prescribes the measured upper edge translation and twist. It excludes the continuing piers, slab bending, adjacent beams, dampers and other storeys. It cannot establish where the building lost equilibrium.

At 3.44 s, 122 attempts had been rejected and their targets had subsequently been reached through recovery. Assigning the leading solver correction to the storey above the lower bounding floor and up to and including the top floor, 21 led on storey 1, 17 on 2 and **two on 15**. The latter were at wall 567, node 19579 (16, 12, 53.9667 m), UX, attempts 365 and 367 targeting 2.90 s. Attempt 369 moved to storey 4. The ranking mixes translation and rotation corrections. It is neither a damage index nor a ranking of residual forces. The original YX global force recorder does not identify the node owning the peak.

The east U has a six-metre web at X = 18 m, two two-metre returns and 50 panels on each of 25 storeys. Forty panels per storey contain a confined zone. Relative mesh, thickness and M45 properties match. Confined section properties match from storeys 3 to 25, with stronger trial confinement on 1 and 2. At 14–16 the confined concrete peaks are 59.60 MPa in the web and 63.19 MPa in the returns. This comparison uses the final layered assignments, including explicit PEER steel layers at 0.74% per direction. The generic reinforcement receipt does not describe those substituted layers. Verify the [layer assumptions](m6_material_review.md) against the intended reinforcement before design use.

| Storey | Gravity above lower cut, kN | East U axial proxy, kN | Centre X drift at 2.89 s, % | Centre Y drift at 2.89 s, % | East web relative Y at 2.74 s, mm |
|---|---:|---:|---:|---:|---:|
| 14 | 137,904 | 16,440 | −0.06560 | −0.11468 | −5.247 |
| 15 | 126,355 | 15,085 | −0.07644 | −0.12554 | −5.316 |
| 16 | 114,805 | 13,724 | −0.08381 | −0.13347 | −5.330 |

Gravity accumulates down the building. The interstorey translation and rotation follow the building's changing shape and load sharing. The rigid diaphragm enforces motion within one floor. It permits different movements between floors. At X = 18 m the imposed relative Y displacement is 3.8 times the signed Y drift ratio plus 6 times the interstorey rotation in radians, in metres. The axial proxies distribute the gravity cut resultants by wall length. They are not measured dynamic axial loads. Differences in compression, strain reversals and crack history change the local tangent even for identical material inputs.

### Reproduction and limits

[Storey controls](m6_storey15.py.md) used the original YX clock and its halved increments through 2.90 s. Changing just the confined core constitutive law to the [peak-matched plastic damage control](m6_peak_control.py.md) gave **six of six** completed local tests, zero retries, maximum free translational imbalance 0.001692 kN or less. The original storey 15 material stopped early in every repeat. The archived web-and-cover-only changes stopped at 1.92 and 1.725625 s. The new original-law tests on 14 and 16 also had difficulty.

Using the storey 15 pier and its own axial estimate with storey 14 motion reached 2.90 s on the original clock but stopped at 1.94875 s on half steps. With storey 16 motion the two clocks stopped at 2.16217 and 2.60125 s. Swapping just the load estimate did not reliably cure the discrepancy. Repeat launches with identical input produced different stops. The archived and new storey 15 results matched through 1.54 s. A fresh run then cut back and eventually triggered the gross-force guard. The full YX model passed 1.54, 1.73 and 1.74 s in six iterations each with maximum assembled force below 0.001 kN. Do not use gross-force rows or partial history maxima for capacity checks.

The common confined boundary response and state updates warrant further investigation. These trials do not isolate a single physical failure. The alternate law changes unloading and energy dissipation. Keep it experimental pending cyclic validation. Preserve accepted and rejected material histories and compare actual local strut strains, secant stiffness, dissipated energy and free-equation balance under repeatable conditions. The [FSAM documentation](https://openseespydoc.readthedocs.io/en/latest/src/FSAM.html) and the [local material tests](m6_concretecm_trial.py.md) explain why a displacement norm alone is insufficient.

## Opening 473 and slab transfer

The revised shared-node XY building is a separate assembly. The 4,250 wall and 14,800 floor panels had positive corner Jacobians. Minimum scaled values were 1 in the walls and 0.707 in the transition slabs. The floor has 925 shared wall joints and 850 complete wall–slab edges. These are connectivity checks. The [spatial controls](m6_opening_refinement.py.md) use a 1 mm imposed translation with elastic walls. They do not test cyclic capacity.

| Subdivisions per panel edge | Total base shear, kN | Hinge shear, kN | Hinge shear with original jamb stations only, kN |
|---:|---:|---:|---:|
| 1 | 12,729.74 | 1,784.34 | 1,784.34 |
| 2 | 12,202.92 | 1,714.94 | 1,691.59 |
| 4 | 12,019.09 | 1,679.01 | 1,622.49 |
| 8 | 11,947.83 | 1,661.20 | 1,562.75 |

With the slab present the coarse hinge shear is 7.41% above the finest continuously connected case. From 4 to 8 subdivisions the shear changes by 1.07% relative to the finer result. With only the original jamb stations, shear is 5.93% lower at the finest grid. That changes the transfer assumption. Refining the wall alone does not guarantee the same interface stiffness.

Four trapezoids in the local slab patch made equal-corner loading inaccurate. The original local approximation moved the slab resultant by 7.8125 mm. Isoparametric integration of all four loads on 12,000 m² of actual building floors matched 77,600 source–node–pattern totals within 1.48 × 10⁻⁹ kN. The [corrected nonlinear replay](m6_refined_joint.py.md) still had large imbalances. No live model was remeshed.

### Benchmarks for the detail

* [Kolozvari et al. (2018)](https://doi.org/10.1016/j.engstruct.2018.08.100) studied coupled walls. [Paulay and Santhakumar (1976)](https://doi.org/10.1061/JSDEAG.0004279) provide a physical comparison with diagonally reinforced short beams. Their span-to-depth ratio of 1.25 is close to 2/1.5 here.
* [Ding et al. (2018)](https://doi.org/10.1016/j.engstruct.2018.05.003) give a closer numerical comparison for shell webs, boundary elements and force transfer into coupling beams. [Sanada et al. (2016)](https://doi.org/10.14455/ISEC.res.2016.89) examined vertically aligned openings. Compare integrated pier forces, chord rotation, shear and opening damage under similar restraints. None validates the particular M6 attachment.

## Preload, modes and dampers

Self weight 213,518.695 kN includes 3,598.937 kN of added edge beams. Wall load 26,100 kN, finishes 18,000 kN and partitions 18,000 kN bring dead load to 275,618.695 kN. All 25 floors, including the confirmed occupied top floor at 95 m, carry 1,920 kN live each.

* The full gravity audit uses 323,618.695 kN, equal to D + L.
* The research preload uses 290,018.695 kN, equal to D + 0.30L. Five increments establish gravity stresses, initial deformation, geometric stiffness and a gravity-loaded state before Kobe. There is no horizontal earthquake load in that figure. Independently, seismic mass uses the same factors under [NBC 105:2025 §5.2 Table 5-1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=53). The table describes weight factors. It does not establish every NLTHA load combination.
* The free horizontal mass is 29,441.467 t after excluding 122.111 t at restrained degrees of freedom. See [OpenSees modalProperties](https://openseespydoc.readthedocs.io/en/latest/src/modalProperties.html).

Edge beams support the core slab edges. For the steel CQC reference the 90% crossing occurs at X mode 9 and Y mode 8. The gravity-loaded sizing basis with 40 host braces removed reaches it at 9 and 13. The original sizing basis captures 94.37% and 93.15% at mode 96. The reference count allows comparison above the threshold. In [48 reduced screens](m6_mode_sensitivity.py.md), truncation at 13 changed individual peak force, travel and work by up to 1.917%, 2.141% and 4.225% versus 96. At 40 all three changes were below 0.010%. This is a comparison against 96, not an infinite-mode error bound. Direct physical-coordinate NLTHA uses three gravity-loaded eigenvalues in its damping setup and does not truncate its building response to 96 modes.

[Taylor Devices metric table, p. 1](https://www.taylordevices.com/custom/pdf/brochures/Taylor%20Devices%20FVD%20Dimensions_Metric.pdf#page=1) lists model 20870, 3,000 kN and ±125 mm, at 975 kg in the selected 1,575 mm clevis-to-base configuration. The 1,803 mm clevis-to-clevis version is 807 kg. At 9.81 m/s² the 40 selected units alone weigh 382.590 kN. The current source diagonal proxy is 457.414 kN. A sensitivity using 20,918.184 mm² steel over 5.5271 m at 7,850 kg/m³ adds about 907.595 kg per link. The provisional total becomes 738.730 kN before remaining hardware, a net increase of 281.316 kN. This assumes the available length is all HSS. Obtain measured lengths and connection masses, check pin inclusion, then replace the existing proxy once in gravity and mass and reverify reactions and modes. See [Taylor's assembly guide, p. 4](https://www.taylordevices.com/wp-content/uploads/Taylor-Devices_Retrofit-Considerations-Guide.pdf#page=4).
