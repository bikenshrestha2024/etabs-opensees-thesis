# Beam and slab equilibrium tests

[Tests](../../../tests/test_net20_equilibrium.py) · [Source guide](../components/nbc105/net20_equilibrium.py.md) · [Derivation](../../validation/NET20_EQUILIBRIUM.md)

Run `python -m pytest -q tests/test_net20_equilibrium.py`. The fixtures cover rigid diaphragm condensation, accidental torque, repeated frame and slab contributions, PDelta geometry, rigid tilt, pure bending, uniform shear and the integrated forces at both sides of a beam. These tests require no solver or project outputs.
