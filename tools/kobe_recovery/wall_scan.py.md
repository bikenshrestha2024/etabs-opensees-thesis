# Checking wall stress and strain after a committed step

Use the [scanner](wall_scan.py) in a fresh worker with one unchanged assembly. Its purpose is to catch a material state change such as the [node 3967 event](m6_joint_reform.py.md) when the solver assembles resisting forces again. The scanner itself only reads cached layer data. The caller decides which force calculation to place between its two observations and must enforce the verdict.

```python
from tools.kobe_recovery.wall_scan import WallScan

scan = WallScan(ops, folder)  # once, after assembly
# Immediately after each successful step and before any force or energy query
scan.capture(ops)
ops.reactions("-dynamic")  # or the existing recording routine that refreshes forces
result = scan.verify(ops)
if not result["passed"]:
    raise ValueError("Inspect Wall_Scan.csv and Wall_Scan_Nodes.csv")
```

By default the [tower assembly](layout_native_build.py.md) must contain 4,250 ShellMITC4 walls. The elastic ShellDKGQ floor uses a different element family. For an isolated experiment pass the complete local shell list explicitly as `tags=...`. The scanner counts every distinct node in `eleNodes` including fixed nodes, diaphragm stations and intersections. An explicit subset checks only the named elements.

The [fitted section factory](m6_fitted_sections.py) enforces seven layers. The scan reads all four integration points, all seven layers including reinforcing steel and all five components of each plate stress and strain vector. The full tally is 119,000 paired vectors per snapshot. Missing components, nonfinite results, unmatched calls and clock changes invalidate the comparison. The native OpenSees 3.8.0 shell probe returned empty results for combined `fiberData` and `stressStrain` requests. Separate `strain` and `stress` calls avoid substituting a section average. The two snapshots occupy about 19 MB of double-precision data. The driver retains no prior history in memory.

## Reading the output

- `Wall_Scan.csv` contains one row per comparison. `time_s` uses the domain clock, which is a load factor during static gravity. `changed_vectors` counts each layer point once if any component changes. The stress location uses one-based integration point, layer and component indices. Signed values at that component are in kPa. Ties select the first entry in ascending element order. If no stress changed the reported position is incidental. `scan_seconds` counts the two snapshots and calculations, excluding the solver refresh and CSV writes.
- `Wall_Scan_Nodes.csv` appears only on change. Each incident node appears once per affected step. Its strain and stress maxima are independent and may occur in different shells. The signed values are the components with the largest absolute before-to-after differences. A node associated with a changed shell identifies a location for joint investigation. A nodal imbalance requires a separate force and moment check including the connected members and constraints.

The comparison passes with exactly unchanged strain and at most 1e−7 kPa absolute stress change, matching the local junction arithmetic check. All numerical changes are reported including those within tolerance. A passed check only describes the two observed states. It cannot establish load transfer through the coupling beams or the accuracy of the constitutive law. The worker must check those separately.

## Verification

Run `python -B -m pytest -q -p no:cacheprovider tests/test_wall_scan.py`. A synthetic domain checks the final shear component of the final layer of panel 4,250, shared nodes, missing vectors, invalid numbers, clocks and repeated samples. In a separate native unit-square coupon with four fully restrained nodes, seven elastic concrete and reinforcing layers and an imposed 0.1 mm corner translation, all 28 pairs were unchanged across 200 reaction checks. Mean elapsed time including reaction assembly and CSV writing was 0.49 ms per comparison in that small test. Measure the full worker independently.
