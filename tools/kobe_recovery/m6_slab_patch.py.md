# Rotation sensitivity beside a shared header

[m6_slab_patch.py](m6_slab_patch.py) builds separate seven-node and nine-node static domains in a fresh OpenSeesPy process. The script reads the staged shared-node XY case, preserves the original files and writes its local checks to `Load_Path/Slab`. Each run replaces the trial outputs in that folder. It never imports the live driver.

## Reproduction

Use the project Python environment and set `M6_OPENING_ROOT` to the private `M6_Edge_Kobe` directory. From the repository root run

```powershell
python -B tools/kobe_recovery/m6_slab_patch.py "$env:M6_OPENING_ROOT"
python -B -m pytest -p no:cacheprovider -q tests/test_m6_slab_patch.py
```

Always use a separate process because the trial wipes its own OpenSees domain. The native regression test runs when the private case variable is set.

## Geometry and supports

The four centre and header-seat pairs are 24706/11578, 23446/8806, 23465/9560 and 23408/7286. The last pair is a geometric control. Each actual patch contains the three source panels sharing its centre. The comparison mesh uses four regular half-metre squares on the same one-metre footprint. The two extra boundary nodes and four regular shell tags are local to this test. The script checks coplanarity, node uniqueness, positive corner Jacobians and unit total area. Both variants use the staged section and [native floor constructor](../../components/model/assembly.py) with its original bending factor.

All nodes have fixed UX, UY and RZ, representing zero incremental motion of a rigid in-plane diaphragm. UZ, RX and RY are free at the centre. Two independent support assumptions test how much the edges influence that response.

- **Corners** prescribe only the four corners. All edge midpoints can bend freely.
- **Perimeter** prescribes all six original boundary nodes. On each originally unsplit one-metre edge, the regular mesh needs one extra midpoint. A cubic Hermite function interpolates vertical displacement and edge slope from the two endpoints. The slope is −RY along positive X and RX along positive Y. The remaining rotation interpolates linearly. This is a specified comparison boundary condition.

The positive and negative cases prescribe ±1 mm UZ at the header seat with all other controlled values zero. Each starts unloaded. A separate rigid tilt check uses the exact plane w = 0.001 + 0.0002 (y − y₀) − 0.0004 (x − x₀) in metres. Every element action must vanish within tolerance. The analysis uses Transformation constraints, RCM, BandGeneral, Newton, one unit LoadControl step and NormDispIncr at 10⁻¹² with 12 iterations available.

## Transfer and signs

Positive Z points upward. The six components are global resisting actions from each element corner, in kN and kN·m. At a restrained joint their sum equals the external reaction required to impose the motion. The action exerted by the slab on its attachment has the opposite sign. The trial checks equality of the nodal sums and native reactions, zero residual at free bending freedoms, and all force and moment resultants about the patch centre. Moment transport includes the lever arm crossed with force. The absolute tolerance is 10⁻⁸ kN or kN·m.

For the regular perimeter case, supplemental midpoint reactions also do work under a seat movement. The `equivalent_` columns transfer them to the original controls through the transpose of the interpolation matrix. Compare these columns for like-for-like reactions. The raw and equivalent reactions represent the same load system and must be read separately. Both satisfy global balance, and their dot products with the corresponding motions must agree within 10⁻¹² kN·m. Reversed commands must reverse the signs of the member and nodal actions.

## Rejected corrections

The [rejection diagnostic](../../components/nonlinear_time_history/failure_evidence.py) retains only the twelve largest absolute entries of the last solution increment. The script reads the first two rejected scans at committed times 2.20 and 2.42 s. These increments belong to failed Newton attempts. They are distinct from accepted displacements, attached loads or residual force measurements.

For each affected patch, the reported case prescribes every available UZ, RX and RY correction on its six boundary nodes. Unreported boundary entries are set to zero for this reference case alone. The measured centre rotations remain comparison targets. Eighteen individual perturbations yield signed influence coefficients. Their sum weighted by the known entries must reproduce the reference result.

For an independent unreported boundary component, the magnitude of the twelfth retained correction gives a numerical upper limit in that component's units. The static interval extends each way by this limit multiplied by the sum of absolute influence coefficients of the missing entries. This bound allows independent signs and gives no probability or causal inference. It applies only to the assumed linear patch. Capturing all surrounding corrections simultaneously would narrow the comparison.

## Outputs

| File | Content |
| --- | --- |
| `Checks.json` | Native version, source and output digests, actual and regular topology, section data, Jacobians and retained corrections |
| `Cases.csv` | Centre motions, raw and equivalent seat reactions and maximum balance discrepancy for 38 cases |
| `Joints.csv` | Signed nodal motions and reactions, support flags and supplemental node flags |
| `Ends.csv` | Six global resisting components for each shell corner |
| `Coefficients.csv` | Signed RY sensitivity per metre of UZ or radian of rotation, with blanks for unavailable corrections |
| `Comparisons.csv` | Observed and calculated centre rotations, retained boundary count and conditional static bounds |

This check excludes the surrounding slab, beams, walls, nonlinear spring, gravity preload, inertia, damping and the full iteration history. A difference in rotation under the same imposed motion demonstrates local mesh sensitivity. It cannot establish a failure cause, determine which mesh predicts the building more accurately or justify a production mesh change.
