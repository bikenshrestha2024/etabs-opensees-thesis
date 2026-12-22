# verify_rc_fiber_mesh.py

[`tools/verify_rc_fiber_mesh.py`](../../../tools/verify_rc_fiber_mesh.py) checks how many concrete fibres the RC sections of
[`definitions.py`](../components/sections/definitions.py.md) need. Each section is a `zeroLengthSection` under constant axial load
(0 for the beam, 0.1 and 0.3 f_c A for the columns) and is bent about y, at 45° and about z. The curvature cycles have
amplitudes of 0.5, 1, 2 and 4 times 2.1 ε_y / smaller side. Every mesh is compared with 40 core fibres per side and 4 cover
layers.

```sh
python tools/verify_rc_fiber_mesh.py --output docs/validation/nltha_sensitivity/RC_Section_Fibre_Mesh.csv
```

It takes about ten seconds. The table and what follows from it for the building:
[NLTHA sensitivity](../../validation/nltha_sensitivity/README.md). It checks the numerical mesh only, not the material curves or the
reinforcement.
