# Three-step M6 tower pilot with the selected dampers

The active study now uses InvertedCommon and InvertedCommonDynamic1. Earlier InvertedDynamic1 results are archived. At C = 5200 the largest equation force was 1.9721e−6 kN in XY and 2.8367e−6 kN in YX. See [matrix and response checks](phase_tangent.py.md) for the three-stage coverage and limitations.

[Driver](tower_steps.py) · [Tests](../../tests/test_tower_steps.py) · [Gravity checks](nodal_phases.py.md) · [Selected device assignment](nodal_devices.py.md)

This pilot applies both horizontal Kobe components to the assembled tower from its frozen seismic preload. It tests the first three 10 ms intervals in each orientation. The [storey 13 cut](kobe_joint_motion.py.md) instead uses prescribed boundary motion. Neither the cut nor a 0.03 s tower prefix establishes high-drift tower response.

## Run privately

Start in `One_Metre` with the [isolated Windows solver](wall_runtime.py.md) and its verified PowerShell argument array `$runtime`. Use the registered interpreter and worker, the inverted-V M6 schedule and the completed `NodePhases/InvertedCommon` gravity audit. Use an unused attempt number from 1 to 99, one process per orientation.

```powershell
$proof = Get-Content Joint_Review/Consistency/NodePhases/Inverted/Report.json -Raw | ConvertFrom-Json
$basis = Join-Path Fitted_Kobe/Verification $proof.runtime.pyd_sha256
$basis = Join-Path $basis Adaptive_3/Cube
python @runtime tower_steps XY "$basis/XY/Native_Assembly_And_Gravity.json" 1 --inverted
python @runtime tower_steps YX "$basis/YX/Native_Assembly_And_Gravity.json" 1 --inverted
```

The worker rebuilds the fitted M45 research tower and installs the selected devices before the five nominal gravity increments. With `--inverted`, it requires the same schedule digest, implementation hashes, active tags, 20 upper beam paths and 36 steel X bays as the inverted-V gravity study. Each pair starts at two original lower corners and meets at the upper beam midpoint. Results go to `NodePhases/InvertedCommonDynamic1/XY` and `YX` for attempt 1. The archived diagonal weights remain proxies. Actual offsets, hardware, connections, upper beam capacity and cyclic material response remain unqualified.

Omitting `--inverted` selects the earlier `NodePhases/Selected` diagonal preload and `Dynamic<attempt>` folders. The saved `Dynamic1` pair used TwinIn, with two parallel axial units on each of 20 inward diagonals. Their end nodes coincide. Preserve these files separately from the inverted-V studies.

The damping inputs come from the corresponding earlier tower receipt. The [regional damping implementation](damped_cut.py) applies mass and initial stiffness coefficients for 2.5% at the two recorded anchor periods. It includes force-based frame segments, beam halves, walls and slab shells. It excludes the links, shear hinges, trusses and transfer arms from stiffness damping. The 100 loaded nodes outside the structural element set receive mass damping only. These coefficients stay fixed for the comparison.

## What each file measures

The [Soil C reader](suite_inputs.py.md) verifies the registered A/B pair. XY applies A to X and B to Y, while YX swaps the components. The acceleration arrays already include the conversion from g to m/s² by 9.81. The additional spectral scale is 1.0. The 40.94 s duration in the motion metadata describes the input.

* `Step1.json` through `Step3.json` record accepted times, Newton iterations, both solver norms, residual peaks, axis responses and peak absolute axial force among the active dampers. The solver uses Transformation, RCM, UmfPack and average-acceleration Newmark with γ = 0.5 and β = 0.25. Each fixed step must converge within 24 iterations with the displacement norm at most 10⁻⁸ and mixed residual norm at most 10⁻⁵. No subdivision occurs.
* The independent reaction screen uses the signed dynamic reactions at each step. It checks slave UZ, RX and RY locally, and accumulates slave UX, UY and RZ on each master, including the eccentric force moment. The selected preload map assigns all 74,100 independent coordinates. The largest absolute component must remain below 0.0001 kN for forces and 0.001 kN m for moments. These are numerical screens.
* `roof_X_mm` and `roof_Y_mm` record total master displacement relative to the support motion, including the static preload offset. The TwinIn gravity roof X offset was about +0.01668 mm. The drift columns are the largest absolute adjacent-master displacement differences per axis divided by 3.8 m, expressed as percentages. They also include preload, omit edge torsion and are not combined vector drifts. Base forces sum the recovered reactions of the 32 physical supports.
* [Wall and coupling scans](assembly_scan.py.md) bracket reaction assembly at each accepted station, covering 119,000 wall layer vectors and 900 coupling elements. The [full refresh comparison](nodal_refresh.py.md) runs at **0.03 s only**. `Nodes.csv` contains one row per node and the largest absolute changes on attached channels during a repeated query at that instant. Blank channels are unavailable. Equal results at unchanged time do not imply zero stress or zero stress variation between steps.
* `Report.json` retains the selected schedule digest, runtime, original motion identity, damping receipt digest, gravity, step rows, node file digest, and repeated-query results. Check `changed`, all step files and both scans. A partial directory without a complete report remains incomplete. Keep `full_record=false`.

## Saved TwinIn observations

The maxima below cover the three accepted steps of each `Dynamic1` run. Both histories needed 4, 4 and 5 Newton iterations. The last repeated query showed zero changes across all available channels on 20,755 nodes. Of these, 20,730 have element end actions and the 25 diaphragm masters have reactions alone.

| Orientation | Force residual kN | Moment residual kN m | Peak unit force kN | Largest X drift % | Largest Y drift % |
| --- | ---: | ---: | ---: | ---: | ---: |
| XY | 3.68 × 10⁻⁶ | 7.78 × 10⁻⁸ | 0.02033 | 0.0001387 | 0.0000621 |
| YX | 2.90 × 10⁻⁶ | 6.54 × 10⁻⁸ | 0.01882 | 0.0000402 | 0.0001564 |

The saved pair predates the added checks for an occupied destination, receipt identity and individual finite damper responses. The archived damping receipts match the expected orientation and model. Only the peak device force was retained in each step file. These quiet initial steps provide no capacity, sizing, full-history, ETABS equivalence or code acceptance result.

From the checkout run `python -B -m pytest -q tests/test_tower_steps.py`. Set `M6_NODAL_ROOT` to the absolute private `Joint_Review/Consistency` directory to verify the earlier `Dynamic1` cases. Set `M6_INVERTED_ROOT` to that directory to verify both `InvertedCommonDynamic1` cases. Each check reads its own preload, the matching schedule and the source damping receipts. The tests perform no native analysis.
