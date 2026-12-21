# Why the inverted V at beam node 4860 sees different vertical forces

[Source](apex_compatibility.py) · [Regression tests](../../tests/test_apex_compatibility.py) · [Corrected storey 13 cut](refined_inverted.py.md) · [Device integration](suite_devices.py.md) · [Common schedule](inverted_design.py.md)

The local cut holds both lower joints fixed and lets the beam move vertically. The elastic modal model allows both feet to move vertically. Applying identical horizontal storey translations does not prescribe the same motion along either inclined damper. Replaying the three joint histories separates this effect from a sign, constitutive or integration error. The replay prescribes the apex motion and therefore cannot predict it.

## Kinematics and sign

Nodes 1204 and 1208 at elevation 45.6 m connect to 4860 at 49.4 m. In bay 3–BC each leg spans 3 m horizontally. The two feet lie on the same grid ordinate. Their horizontal X translations coincide under the [OpenSees rigid diaphragm constraint, §3.1.5.2, note 2](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html). The modal vectors and response must satisfy that condition. The diaphragm leaves vertical translations free.

For either displacement or velocity, use `H` for the apex X relative to the feet, `V` for the apex Z relative to the mean of the feet and `D` for half of Z at 1208 minus Z at 1204. With leg length `L`, let `c=3/L` and `s=3.8/L`. The work-conjugate relations are

- Leg 105009 from 1204 has extension `s V + c H + s D`.
- Leg 105010 from 1208 has extension `s V − c H − s D`.
- The upward force on the beam is `−s (F105009 + F105010)`. The element resisting action has the opposite sign.

These relations use each original nodal axis as specified for [twoNodeLink, §4.2.5.1](https://openseespydoc.readthedocs.io/en/latest/src/twoNodeLink.html). Both legs have only direction 1 active. Displacements are incremental from the preloaded state. In the fixed-foot cut only, invert the two leg projections with D = 0 and verify recovered X against the independently saved imposed motion. In the modal model recover all three X and Z motions from independently extracted mass-normalized shapes, including sign alignment with the retained basis. Recheck both leg projections against the original 96-mode basis.

## Controlled test

1. Keep the model, seismic preload and the common inverted V properties. Each leg uses C = 5,200 kN/(m/s)^0.4, K from the checked M6 schedule and exponent 0.4. These values are project assumptions. The [OpenSeesPy ViscousDamper reference, §4.14.5.4](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) defines the series spring and dashpot.
2. Verify the registered Kobe pair and the original XY and YX modal runs. Reintegrate the 96-mode system coupled to all 40 devices over 0–7 s, retaining every 0.3125 ms state. Linearly interpolate the registered acceleration between 10 ms knots, as in the [modal integrator](layout_kernel.py.md). Check signed leg forces against all 701 saved input times. Read only the completed, balanced 32-subdivision histories of the corrected cut.
3. For each assignment run three separate OpenSees domains. Use either the local motion, the modal motion, or the local X and modal Z at all three joints. Supply displacement and velocity with [imposedMotion, §4.8.3.3](https://openseespydoc.readthedocs.io/en/latest/src/imposedMotion.html) and verify each history. There is one unexcited transverse mass equation to keep the transient system nonempty. The Y direction is orthogonal to both axial links and stays at rest. No such mass is added to the building.
4. Independently integrate the two [Maxwell equations](suite_devices.py.md) by RK4 from zero force, using both displacement and velocity knots. Substitute each of V, H and D and each two-component combination over the full history. These are diagnostic replays without structural feedback. Nonlinear effects do not add linearly.

## Measured maximum absolute differences in signed vertical action

Every row below compares simultaneous values against the fine reduced-model action over 22,401 states, in kN. The first row uses recorded local actions. Each substitution starts from local motion. Only the named components use modal histories.

| Input | XY | YX |
|---|---:|---:|
| Fixed-foot cut | 973.463 | 577.884 |
| H only | 973.465 | 577.854 |
| D only | 509.696 | 661.994 |
| V only | 114.424 | 169.609 |
| V and D, independent RK4 | 0.02656 | 0.04673 |
| All three Z paths with local X, OpenSees | 0.02619 | 0.04680 |
| All modal paths, OpenSees | 0.00059 | 0.00077 |

At 4.70 s XY the two modal feet rise 1.778 and 15.174 mm. The apex rises 8.190 mm, or **−0.287 mm relative to their mean**. The cut feet remain stationary while the apex rises 4.874 mm. The modal and local horizontal movements relative to the feet are both about 0.407 mm. The signed vertical actions on the beam are +82.30 and −890.70 kN respectively. Thus the largest issue is the changed relative vertical motion and the unequal movement of the two feet. The fixed-foot demand remains relevant as a sensitivity case.

Native replays reproduce both local apex histories within 3 × 10⁻⁹ kN. The installed OpenSeesPy and wall-research binaries differ. Their fingerprints are kept separately. The maximum change per leg between the refined modal run and archived common times is 0.00014 kN. None of these values sets an acceptance tolerance. A coupled high-drift tower response and checks of anchorage and the beam are still needed.

## Reproduction

Run in a fresh process in the private One_Metre workspace with the reviewed checkout on PYTHONPATH, after `interface_shapes` and `refined_inverted --common`. Use sequential MKL. The rig wipes its own domain between tests.

```powershell
python -B -m tools.kobe_recovery.apex_compatibility
```

The command creates `Joint_Review/Consistency/NodePhases/Apex_compatibility.json` exclusively. It records source hashes, separate solver fingerprints, controls, component substitutions and states at the peak local action and largest signed gap on the 10 ms sample grid. Keep the previous receipt if repeating a test in another directory.
