# Stiffness trials for braces and plates

[Source](../../../../components/nbc105/p28_interaction.py) · [Methods, values and limits](../../../validation/P28_LINEAR.md)

Solves one layout in ULS or SLS with reduced stiffness of the brace ends or the steel plate at unchanged mass. `rib_section` gives area and inertia of a rib option, `install` puts the trial into the model and `solve` writes the member forces. No earthquake run starts here.
