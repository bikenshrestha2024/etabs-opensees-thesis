# M6 wall cuts with compression peak controls

Use these tests to separate the change in the web and cover concrete from the change in the confined middle layer. They run in fresh OpenSeesPy processes. Only the prescribed-motion cuts use this script. The unmodified shared-node histories retain their FSAM sections.

Stage [the source](m6_peak_control.py) and its dependencies beside the private one-metre workers or run it by absolute path from that folder. First run the [confined compression tests](m6_wall_law_trial.py.md), [peak fit](m6_wall_law_calibration.py.md) and [web check](m6_web_law.py.md). Use the same project Python and import paths described in [M6.md](M6.md).

```text
python m6_peak_control.py original --gravity
python m6_peak_control.py original
python m6_peak_control.py web
python m6_peak_control.py core
python m6_peak_control.py core --attempt 2
python m6_peak_control.py core --split 2
python m6_peak_control.py core --yx
python m6_peak_control.py both
python m6_peak_control.py both --attempt 2
python m6_peak_control.py both --split 2
python m6_peak_control.py both --yx
```

The gravity export records five 0.2 load increments. Its nonpositive times are relative pseudo-times. The XY case uses the [east U roof model](m6_corner_trial.py.md) with 12 slab panels and in-plane history, estimated vertical loading, two storeys and no imposed FVD end loads. Each layer record samples panel 106138 at four integration points. Layers 1 and 7 are covers and layer 4 is the middle matrix. In-plane principal strains use half the engineering shear. Stress is in kN/m². Rerun [the same-strain check](m6_layer_replay.py.md) to distinguish changes on commit from strains imposed later.

The independent YX controls reuse [the storey 16 and 18 tests](m6_east_controls.py.md), including geometry, axial load, Rayleigh damping and a 2.74 s target at 5 and 10 ms. They check local motion and omit ground acceleration. Files stay in Load_Path/Law/Cuts. The terminal time of a cut cannot be interpreted as the time reached by a building.

## Findings

The original XY control stopped at 2.785 s. Changing the web and covers alone left the 4080 Y discrepancy of 81.800 kN intact. Changing the confined matrix removed that local jump. Core-only and combined controls both reached 2.8015625 s with zero retries. The repeated combined controls gave identical histories. Web and cover peak compression had little effect over these small strains. The peak compression magnitude at panel 106138 was only 10.71 MPa in the original cover and 9.29 MPa in the core. The [FSAM crack check](m6_layer_replay.py.md) explains the specific local event at 2.59 s.

Retain the existing design assumptions and source geometry in other models. The pressure-dependent friction, opening and closing of cracks and cyclic degradation in [FSAM](https://opensees.berkeley.edu/wiki/index.php/FSAM_-_2D_RC_Panel_Constitutive_Behavior) differ from the [plastic damage model](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html). The target compression fit alone is insufficient for equivalent cyclic response.
