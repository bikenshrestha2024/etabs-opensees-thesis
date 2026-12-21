# V and inverted-V force screen

The grid also accepts 4800, 5000 and 5200. The [shared selection](inverted_design.py.md) compares those three and 5471. Earlier results below retain their original trial properties.

[Driver](chevron_screen.py) · [Beam work points and installation precedents](apex_projection.py.md) · [Modal equations](layout_kernel.py.md) · [Connection and sizing references](nodal_sources.md)

Use this study to compare two inclined fluid viscous dampers meeting at a beam midpoint. A V meets the **lower** beam. An inverted V meets the **upper** beam. For M6 each option uses 40 legs at 20 apices, with the 36 separate steel X bays retained. This is a research comparison on an elastic structural basis with nonlinear Maxwell devices. The screen neither selects hardware nor demonstrates beam or joint capacity.

## Reproduce in the private study

Start in One_Metre with the [research runtime](wall_runtime.py.md), the reviewed checkout on PYTHONPATH, the [original bases](layout_basis.py.md) and the paired records available. Each extraction needs a fresh basis folder. Reuse a verified existing chevron basis when comparing additional cases. Each response command needs its own fresh output folder. Preserve previous evidence.

```powershell
python -B -m tools.kobe_recovery.layout_basis M6 Layouts_Study/Diagonal/Apex/Bases --chevron
python -B -m tools.kobe_recovery.chevron_screen M6 V
python -B -m tools.kobe_recovery.chevron_screen M6 Inverted
```

M2 and M4 use the same commands with the layout changed. The extraction validates the staged model and seismic preload, removes the scheduled fluid links for the modes and records both sets of leg projections. The response driver compares the link plan and periods against the original reference, verifies the file digests and reconstructs both midpoint lists from the mesh. It substitutes the chosen projected directions in the coupled equations. Agreement of periods alone cannot establish convergence of the local beam response.

For each of 16 event and component assignments the driver runs nominal, 0.85 and 1.15 times the nominal per-leg coefficient. The default is 5,471. Use `--nominal` with 5471, 5800, 6000, 6200, 6400 or 6600. Each alternate coefficient has a distinct output name. The [selected inverted V study](inverted_design.py.md) lists the tested grid by model. Coefficients are in kN/(m/s)^0.4. The [kernel](layout_kernel.py) uses exponent 0.4, 2.5% structural modal damping and the [screen stiffness](layout_screen.py) of 362,478.46 kN/m per leg. These are controlled comparison values. Reassess the shorter assembly's actual series stiffness, usable stroke, speed, energy and force rating before sizing.

## Interpret the beam force

For each apex and saved time sample, form the vector sum of both **signed simultaneous** leg forces. Positive axial force denotes tension. Use unit directions from the apex toward the two outer corners. Let the legs point left and right in the bay plane, with signed forces `F₁` and `F₂`. For `L = √(3² + 3.8²) m` the forces applied by the devices to the beam are

- `Fz = +(3.8/L)(F₁ + F₂)` for V and `Fz = −(3.8/L)(F₁ + F₂)` for inverted V, positive upward.
- `H = (3/L)|F₂ − F₁|` for either orientation. The general implementation uses the horizontal vector norm in global XY.

Opposite equal forces cancel vertically while their horizontal actions add. Unbalanced legs leave a vertical point force. Combining individual absolute peaks would lose the signs and simultaneity. The reported force is the device contribution only. Gravity, frame action and other concurrent effects must be included when checking the beam.

**Read the controlling row carefully.** The driver selects the largest sampled `|Fz|` over all apices and times of each case. `apex` is the beam node tag, `t_s` is elapsed time, `Fz_kN` retains its sign and `concurrent_H_kN` is the horizontal magnitude at that **same node and instant**. A different sample can govern horizontal demand or the resultant. The nested `apex` case in each coefficient's report governs absolute vertical action. Its other case summaries may peak at different times. The independent envelope maxima may also come from different records.

### Signed reconstruction from existing M6 results

For nominal 5,471, Kobe XY, the following checks use the two simultaneous entries of `force_kN` in each orientation's `History.npz`, paired by row with `Midpoints.json`. Substitution into the equations reproduces the `Cases_5471.csv` values to the precision shown.

| Geometry | Apex | Time (s) | Leg forces (kN) | Fz (kN) | Concurrent H (kN) |
|---|---:|---:|---:|---:|---:|
| V | 10345 | 6.35 | +240.158 and −731.485 | −385.634 | 602.073 |
| Inverted V | 6482 | 7.23 | +86.228 and +424.963 | −401.225 | 209.896 |

These are two case-specific checks of arithmetic. They provide no independent validation of the structural model.

## Outputs and numerical limits

Under `Layouts_Study/Diagonal/Apex/<layout>/<direction>`, an alternate nominal adds a suffix such as `V_6000`. Each `Cases_<coefficient>.csv` records the cases for one actual coefficient. `Report.json` carries their envelopes, the controlling vertical case, source and driver hashes, and input identities. Only nominal Kobe XY and YX receive the additional history and storey exports. Roof and piston stroke use mm, drift uses percent, base and leg force use kN, speed uses m/s, acceleration uses m/s² and device work uses kJ.

The [integration comparison](diagonal_screen.py) uses 2.5 and 1.25 ms internal steps. The 0.5% relative tolerance covers the [defined peak vector](layout_screen.py) of roof displacement, drift, base, acceleration and device quantities. **Apex force is outside that test.** It is reconstructed from the finer run's history stored at motion sample intervals. Internal peaks between saved samples can be missed. The 96-mode cutoff and horizontal participation checks also leave local vertical resolution unverified. Before a connection decision, check finer output spacing, additional modes or direct integration, signed joint equilibrium, collector transfer, support flexibility, beam shear and bending, anchorage, out-of-plane stability and full stroke clearance.

R. Xie, G. W. Rodgers and T. J. Sullivan (2022), [*Journal of Earthquake Engineering* 26(11), 5907–5926, abstract and model discussion](https://doi.org/10.1080/13632469.2021.1911879), explain how support flexibility can alter force phasing in a damped single-degree-of-freedom system. The paper motivates sensitivity checks. Its numerical outcomes cannot be transferred directly to M6. See the [project notes](nodal_sources.md) for connection limitations and the NBC 105:2025 design basis. The [tests](../../tests/test_diagonal_screen.py) check signed load recovery on both axes and both apex elevations.
