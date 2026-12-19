# Saved M6 connection audit

Run [m6_connectivity.py](m6_connectivity.py) in the repository with a private M6 case folder and a new output filename. For example, if `$homeM6` points to the study's `M6_Edge_Kobe` directory, run

```powershell
python -B tools/kobe_recovery/m6_connectivity.py "$homeM6/XY_02" "$homeM6/Load_Path/Connectivity.json"
```

The standard-library reader imports the [project support list](../../components/model/support_case_contract.py). It reads only static model and assembly files, hashes them, and writes one deterministic JSON report. A byte-identical rerun succeeds. A different report needs a new filename. Invalid inputs raise an error before publication. Keep reports private. No model, solver process or time-history file is changed.

## Interpreting the report

- The audit checks the staged source coordinates, frame endpoints and sections, area corners, original diaphragm memberships, support flags, six-component release records and derived frame chains against the remeshed model. The 50 proposed edge beams are identified separately. The original EDB digest may be unavailable.
- Graph reachability uses frame and panel incidence before adding constraint links. Each replaced header contributes connectivity through its original nine joints. The element map must show six beam segments, a hinge and fourteen transfer elements per header. See [the lintel builder](../../components/model/lintel_beam_hinge.py). This check does not independently measure embedded-element slip.
- Shared edges require the same two node tags. The geometric check also looks for nodes strictly inside slab, wall and RC edges, including skew edges. Coincident payload tags are checked at seven decimal places in metres. Diaphragm masters and the duplicated shear-spring nodes are separate by design.
- Floor constraints tie UX, UY and RZ. The master fixes UZ, RX and RY. Floor slave nodes retain those three motions. All 32 physical support nodes and the generated base stations have zero motion under the fixed-base model. The 44 archived mesh points describe a different mesh. Each regenerated station follows the first fixed anchor. Reaction recovery uses both anchors. Six unit force and couple checks compare the resultants about the global origin, in kN and kN·m. Equal totals alone cannot establish pointwise support equivalence.
- The expected equation count starts at six per payload, master and generated lintel node. Subtract six per support and base station, three per master and three per floor slave. Compare this prediction with separately recorded native equation counts. The audit excludes rejected-step scans and makes no convergence claim.
- The [nonlinear assembly](../../components/model/assembly.py) uses the source brace release pattern to select axial members. Each replacement device must retain the original brace endpoints at a column and a wall. Source rigid end offsets are listed by RC member in metres. This research assembly omits those joint offsets. This difference warrants a separate stiffness comparison.

The status `TOPOLOGY_CHECKED` is limited to the saved evidence and the stated connectivity checks. It cannot validate member capacities, force distribution, seismic performance or ETABS equivalence. The audit neither applies loads nor combines full 1D+1L gravity with the separate NBC 105:2025 Table 5-1 seismic weight.

Run the [regression tests](../../tests/test_m6_connectivity.py) with `python -B -m unittest discover -s tests -p test_m6_connectivity.py -v`.
