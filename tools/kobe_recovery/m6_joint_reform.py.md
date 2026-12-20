# Stress change during force reassembly

A fresh replay of the [source-mass cut](m6_joint_inertia.py.md) reproduces the first 2.5 ms history imbalance. It reads the archived displacement schedule for that case through 0.8325 s and checks the model and history digests. It preserves the entire numerical setup, including the substeps. It never continues past the first failed equilibrium check.

## What changed at 0.8325 s

Node 3967 is shared by wall 13 shells 106043, 106044, 106048 and 106049. For each of the 112 combinations of four elements, four material points and seven layers, the driver records strain and stress before and after the first force assembly. A second dynamic reaction assembly checks repeatability. The two command orders give the same finding.

| Observation | 0.83125 s | 0.83250 s |
|---|---:|---:|
| Changed layer stress vectors | 0 | 1 |
| Maximum absolute strain change | 0 | 0 |
| Largest absolute layer stress change (MPa) | 0 | 1.791801 |
| Changed vectors on the second assembly | 0 | 0 |
| Node 3967 free Y component (kN) | −2.83e-11 | −55.6331 |

The only change was at shell 106048, material point 4, concrete layer 1. Its first in-plane stress moved from −28.198727 MPa to −26.406927 MPa. The node displacement, velocity and acceleration did not change. The native mixed right-hand-side norm was 8.0655e-7 before reassembly at the failed station. The free component exceeded the independent 1e-4 kN balance threshold. The native dual test alone was insufficient. Both runs produced finite recorded values.

## Independent calculation at node 3967

This is the source-mass **0.300% nominal peak reversal** of the storey 13 cut. Its time is local to the imposed motion. The 2.5 ms schedule had subdivided to 1.25 ms. At 0.83250 s the solver finished 18 iterations with a displacement increment norm of 7.00015e−10 against 1e−8 and a mixed residual norm of 8.06550e−7 against 1e−5. The independently assembled free-node force failed. At this same station the coupling end check was about 6.82e−13 kN. Keep the failed row for diagnosis and end the balanced prefix at 0.83125 s.

The reactions-first trace and the element-force-first trace agree on the affected layer and all three in-plane stress changes. The [numerical regression](../../tests/test_m6_joint_diagnostics.py) integrates those changes without a solver. This also checks the sign and size of the apparent residual independently of the element force output.

- The model maps wall 13 to elements 106023 through 106052. Shell 106048 has nodes 3966, 1209, 3971, 3967. Its local axes are +Y and +Z. Width w = 1 m, height h = 2.3/3 m, outer layer thickness t = 0.117275096217 m. The affected layer is the outer concrete of a boundary panel.
- At point 4 of this rectangular shell, for node 4, let q = (1 + 1/√3)/2. The bilinear shape derivatives are −q/w and +q/h. Integration weight including thickness is w h t / 4. The changes (Δσ11, Δσ22, Δτ12) are (+1791.800752, +594.676809, −1032.251110) kPa. Transverse shear stayed unchanged.
- Multiplying the stress changes by those derivatives and the weight gives ΔFY = −31.764370 − 23.868730 = **−55.633100 kN** and ΔFZ = +18.299360 + 13.750705 = **+32.050064 kN**. The second term in FY comes from shear. The change in σ11 alone explains only part of the residual.
- With the layer centroid at −(0.6 − t)/2 along X, ΔMY = **+7.735682 kN·m** and ΔMZ = **+13.427742 kN·m**. Using full precision, the differences from the six observed reaction components are below 2e−9 in the respective units. This tolerance checks the archived arithmetic alone.

The 0.010 kN and 0.010 kN·m [tower screens](layout_native.py.md) apply only to new workers and fully unrestrained nodes. The older pilots do not have this evidence. A numerical stop calls for constitutive and equilibrium review before any physical interpretation.

## Interpretation

[OpenSees 3.8.0 ShellMITC4.cpp lines 1192–1214](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/shell/ShellMITC4.cpp#L1192-L1214) form resisting forces by reassembling the residual. [Line 1604](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/shell/ShellMITC4.cpp#L1598-L1609) sends the section strain through a new trial update. [PlasticDamageConcretePlaneStress.cpp lines 200–230](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L200-L230) reconstruct the increment from committed history. [Lines 377–438](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L377-L438) use that increment in the plastic and damage updates. An identical total strain can therefore enter a different calculation after commit.

This observation rules out a changed acceleration at the affected node during the force query. It shows a local stress inconsistency in this replay. Determining the precise constitutive branch would require internal state instrumentation. This evidence does not establish a software defect for every loading path, actual concrete failure, or the cause of every tower rejection. A matching force-query order in the tower should be checked independently before accepting its local results.

## Reproduce

Use the [inertia guide](m6_joint_inertia.py.md) to create the reference. Each command starts at gravity. The first queries dynamic reactions first. The second requests element forces before dynamic reactions.

```powershell
$reaction = Join-Path $study 'ReformReaction'
$env:M6_REFORM = Join-Path $study 'ReformForce'
python -B -m tools.kobe_recovery.m6_joint_reform --direct $direct --worker-repo $env:KOBE_WORKER_REPO --reference $prior --out $reaction
python -B -m tools.kobe_recovery.m6_joint_reform --direct $direct --worker-repo $env:KOBE_WORKER_REPO --reference $prior --out $env:M6_REFORM --forces-first
python -B -m pytest -q -p no:cacheprovider tests/test_m6_joint_diagnostics.py
```

## Tracing the first inconsistency

The driver records the in-plane strain and stress triple at shell 106048, point 4, layer 1 at each gravity and motion commit before force queries. A stopped schedule records the attempt and last sampled state. Reproduce the original path with a fresh destination named `Joint_Review/Consistency/ReferencePoint`. Use [the independent material update](wall_point.py.md) and [single-quad test](wall_replay.py.md) to distinguish a constitutive change from a change in global motion. The [experimental source change](wall_source.py.md) requires new checks at the junction.
