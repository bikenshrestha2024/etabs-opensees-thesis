# Selected inverted V dampers

The thesis study uses two inclined fluid viscous dampers in each existing damper bay. Each lower corner connects to the **same upper beam midpoint**. Each work line has a horizontal projection of 3 m, a rise of 3.8 m and a length of 4.84149 m. This is the pin-to-pin assembly length including extensions. A cylinder length cannot be inferred from it. The [projection](apex_projection.py.md) requires a unique existing node with a beam on both sides. The [native worker](layout_native_inverted.py.md) checks both segments again in the assembled domain and replaces the original links before gravity. It preserves the original tags for traceability.

M0, M1, M3 and M5 have no FVDs. M2 and M4 have 10 pairs each at storey 13. M6 has 10 pairs at each of storeys 13 and 25. The steel X braces in separate bays remain, including all 36 such bays in M6. These layouts are alternatives. Their 80 leg records span three different models.

## Common device comparison

Use the same properties at every matching location. This experiment uses one uniform device. Reconcile the storey, axis, named bay, lower node and upper midpoint. Element numbers can differ. At storey 13 all 20 work lines must agree between M2, M4 and M6. The 20 additional lines at storey 25 occur only in M6. Blank cells in Grid_match.csv indicate absent devices. Each symmetric pair has identical properties.

Test nominal coefficients of 4800, 5000, 5200 and 5471 kN/(m/s)^0.4 on all three layouts, using the same record assignments. At each nominal C run the three factors 0.85, 1.00 and 1.15 on eight pairs in XY and YX. That gives 576 reduced nonlinear-device histories using 96 elastic structural modes. Minimize the worst nominal centre drift across the three layouts among coefficients eligible for **all three**. Resolve a tie by the smaller coefficient. Choose 5200 for the present study. A different grid, target, physical property limit or calibration can change this answer.

| Model | Legs | Governing drift % | Per-leg force bound kN | Travel mm | Supplemental kN | Remaining kN |
|---|---:|---:|---:|---:|---:|---:|
| M2 | 20 | 1.00875 | 2645.10 | 41.75 | 2937.78 | 62.22 |
| M4 | 20 | 1.00602 | 2432.34 | 39.68 | 2701.48 | 298.52 |
| M6 | 40 | 0.87462 | 2505.72 | 37.50 | 2782.98 | 217.02 |

Use the greater of the internal force peak and 1.15 C times maximum piston speed to the power 0.4, enveloping all three property sets. For the supplementary comparison multiply the envelope speed by 1.30 before taking the power. This post-process keeps the original accelerograms and response unchanged. It combines adverse properties and a higher speed without assuming their peaks coincide. The assumed limits are 3000 kN and 125 mm, with 10 mm allowance added to absolute travel. M2 controls. At 5471 its supplemental demand is 3084.25 kN. Keep the previous per-layout sizing in the archive.

The speed scenario draws on [BSSC for FEMA, 2015 NEHRP Recommended Seismic Provisions, P-1050-1, §18.2.4.6, p. 126](https://www.wbdg.org/FFC/DHS/fema_p_1051_pt1and2_2015.pdf#page=126). That US provision addresses particular redundancy and hazard conditions, including displacement. Here the multiplier is a research sensitivity only. Its application to this building, MCER equivalence, force qualification and displacement compliance have not been established. [Ö. F. Özkaya and M. Gürbüz (2026), Efficacy of fluid viscous damper placement strategies on the seismic response of an irregular high-rise composite building](https://doi.org/10.1007/s10518-026-02428-6), Bulletin of Earthquake Engineering 24, 4377–4407, Eq. 1, Fig. 3 and §2.3, illustrate placement comparisons and a velocity exponent of 0.4. That building has a different structural system. Neither paper supplies this project's coefficient or joint resistance.

The 0.4 exponent, 362,478.46 kN/m axial stiffness per leg, 2.5% modal damping, coefficient grid, tolerances, travel allowance and limits come from the [study setup](chevron_screen.py.md) and [sizing assumptions](layout_sizing.py.md). They are project inputs and search choices. Verify purchased-device bounds, temperature, speed, stroke, energy, fatigue, pins, anchors, clearances, connection stiffness and added mass independently. The shorter extensions can change effective stiffness and the vertical reaction at the upper beam. Check local bending, shear, collector forces, stability and out-of-plane rotation.

## Reproduction

In a fresh private output tree with the verified bases, run `python -B -m tools.kobe_recovery.chevron_screen M2 Inverted --nominal 5200` for each of the twelve model / coefficient combinations. Reuse completed folders only after checking source identities. Run `python -B -m tools.kobe_recovery.inverted_design M2`, then `python -B -m tools.kobe_recovery.inverted_demands M2`. Repeat for M4 and M6. Output goes to Layouts_Study/Common. See [sizing and joints](inverted_review.py.md), [alternative layouts](mirror_compare.py.md), [independent replay](suite_devices.py.md), [time refinement](modal_sensitivity.py.md), [joint capacity](apex_capacity.py.md), [joint paths](attachment_path.py.md) and [stiffness](phase_tangent.py.md). The native --inverted worker rechecks the chosen value before replacing the legs.

## Sources and scope

* D. A. Lee and D. P. Taylor (2001), [Viscous damper development and future trends](https://doi.org/10.1002/tal.188), *The Structural Design of Tall Buildings*, 10, 311–320. The [authors’ technical copy, PDF page 5, §6.3, Fig. 9](https://www.taylordevices.com/wp-content/uploads/65-Viscous-Damper-Dev.pdf#page=5) describes a damper in each chevron leg. Section 6.4 describes a separate horizontal arrangement. These are geometry precedents.
* [Fuji Engineering, High Performance Structures with Viscous Dampers](https://fujiengineering.com/high-performance-structures-with-viscous-dampers/), headings “Diagonal”, “Chevron” and “Damped Outrigger Systems”. The selected legs act along inclined lines. Fuji's horizontal chevron and vertical outrigger-tip installations have different kinematics.
* FEMA, [NEHRP Recommended Seismic Provisions, Design Examples, P-1051, Chapter 16, §§16.3.2–16.3.3, pp. 16-11–16-15](https://www.wbdg.org/FFC/DHS/fema_p_1051_design_examples_2015.pdf#page=848), placement, articulation and preliminary sizing. This example supplements the project basis, NBC 105:2025.
* [OpenSeesPy, ViscousDamper Material](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html), K_el, Cd and alpha. See [implementation, force law and limitations](nodal_sources.md) and [regression checks](../../tests/test_inverted_design.py).
