# Selected inverted V dampers

The thesis study uses two inclined fluid viscous dampers in each existing damper bay. Each lower corner connects to the **same upper beam midpoint**. Each work line has a horizontal projection of 3 m, a rise of 3.8 m and a length of 4.84149 m. This is the pin-to-pin assembly length including extensions. A cylinder length cannot be inferred from it. The [projection](apex_projection.py.md) requires a unique existing node with a beam on both sides. The [native worker](layout_native_inverted.py.md) checks both segments again in the assembled domain and replaces the original links before gravity. It preserves the original tags for traceability.

M0, M1, M3 and M5 have no FVDs. M2 and M4 have 10 pairs each at storey 13. M6 has 10 pairs at each of storeys 13 and 25. The steel X braces in separate bays remain, including all 36 such bays in M6. These layouts are alternatives. Their 80 leg records span three different models.

## Selection evidence

The requested geometry is fixed. The [selection](inverted_design.py) minimizes the worst nominal absolute centre interstorey drift across eight horizontal record pairs in both XY and YX, among tested coefficients passing the separate force and travel checks. A tie favors the smaller force bound. The 96-mode elastic structure has nonlinear Maxwell links. This comparison gives no general optimum across geometries or a full nonlinear building result.

| Model | Tested C per leg in kN/(m/s)^0.4 | Chosen C | Peak drift (%) | Force bound (kN) | Travel (mm) | Next larger trial (kN) |
|---|---|---:|---:|---:|---:|---:|
| M2 | 5471, 5800, 6000 | 5800 | 0.9942 | 2936.42 | 41.32 | 3032.99 |
| M4 | 5471, 6000, 6200, 6400, 6600 | 6400 | 0.9688 | 2979.99 | 38.48 | 3070.51 |
| M6 | 5471, 6000, 6200, 6400 | 6200 | 0.8609 | 2970.53 | 36.25 | 3062.45 |

For each value of C, solve 16 motions at 1.00, 0.85 and 1.15 times that value. Across these 48 trials use the larger of the maximum simulated absolute leg force and 1.15 C times the maximum absolute piston speed raised to 0.4. Add 10 mm to maximum absolute piston motion. Apply provisional limits of 3,000 kN and 125 mm per leg. M4 has only 20.01 kN of headroom. A demand below this assumed limit supplies no reserve for unexamined effects. The [device tables](inverted_demands.py.md) repeat the checks by tag and include simultaneous connection actions.

The 0.4 exponent, 362,478.46 kN/m axial stiffness per leg, 2.5% modal damping, coefficient grid, tolerances, travel allowance and limits come from the [study setup](chevron_screen.py.md) and [sizing assumptions](layout_sizing.py.md). They are project inputs and search choices. Verify purchased-device bounds, temperature, speed, stroke, energy, fatigue, pins, anchors, clearances, connection stiffness and added mass independently. The shorter extensions can change effective stiffness and the vertical reaction at the upper beam. Check local bending, shear, collector forces, stability and out-of-plane rotation.

## Reproduce

From the private One_Metre directory, prepare the verified [chevron bases](chevron_screen.py.md). Use the research environment and the reviewed checkout on PYTHONPATH. Keep earlier results separate. For each model, run the first line for every C in its row, then publish once and build the demand tables. Existing completed trials can be reused.

```powershell
python -B -m tools.kobe_recovery.chevron_screen M6 Inverted --nominal 6200
python -B -m tools.kobe_recovery.inverted_design M6
python -B -m tools.kobe_recovery.inverted_demands M6
```

The selected schedules under `Layouts_Study/Inverted/Selected` are separate from the earlier diagonal trials. The reader checks the source model, modes, midpoint assignment, plan and trial receipts. It reconstructs the tabulated envelopes, eligible candidates and all endpoints before use. Published Kobe CSVs contain 4,095 sample times per orientation through 40.94 s. Follow the [report steps](inverted_review.py.md) and [new native entry point](layout_native.py.md). Use `--inverted` for each new damped research run. Commands for reproducing earlier studies and the archived queue still use their own original inputs. Never pool the two sets as the same configuration.

## Sources and scope

* D. A. Lee and D. P. Taylor (2001), [Viscous damper development and future trends](https://doi.org/10.1002/tal.188), *The Structural Design of Tall Buildings*, 10, 311–320. The [authors’ technical copy, PDF page 5, §6.3, Fig. 9](https://www.taylordevices.com/wp-content/uploads/65-Viscous-Damper-Dev.pdf#page=5) describes a damper in each chevron leg. Section 6.4 describes a separate horizontal arrangement. These are geometry precedents.
* [Fuji Engineering, High Performance Structures with Viscous Dampers](https://fujiengineering.com/high-performance-structures-with-viscous-dampers/), headings “Diagonal”, “Chevron” and “Damped Outrigger Systems”. The selected legs act along inclined lines. Fuji's horizontal chevron and vertical outrigger-tip installations have different kinematics.
* FEMA, [NEHRP Recommended Seismic Provisions, Design Examples, P-1051, Chapter 16, §§16.3.2–16.3.3, pp. 16-11–16-15](https://www.wbdg.org/FFC/DHS/fema_p_1051_design_examples_2015.pdf#page=848), placement, articulation and preliminary sizing. This example supplements the project basis, NBC 105:2025.
* [OpenSeesPy, ViscousDamper Material](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html), K_el, Cd and alpha. See [implementation, force law and limitations](nodal_sources.md) and [regression checks](../../tests/test_inverted_design.py).
