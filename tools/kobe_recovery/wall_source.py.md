# Research trial for the plane stress concrete update

The [437-step point reconstruction](wall_point.py.md) and [native single-element test](wall_replay.py.md) isolate the jump in the [wall cut](m6_joint_reform.py.md). A prescribed strain history cannot predict a free junction's motion. Check the surrounding elements again after rebuilding.

## Why a branch matters

The reviewed [OpenSees implementation, lines 377–438](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L377-L438) tests a reduction of the effective stress. When neither reduced driver passes its current threshold, the implementation discards the plastic increment and uses the original stress. The reduced drivers still govern that first damage update. A zero increment at the next evaluation computes the drivers from the original stress. The damaged stress can then change at fixed total strain. In the captured step the compressive driver fell from 26,948.561 to 11,307.529 kPa against a 24,777.003 kPa threshold.

The proposed change restores both drivers only in this discarded branch. The [derivative calculation, lines 807–853](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L807-L853) follows the same positive multiplier condition as the stress calculation. This avoids dividing by the zero sentinel. This is a project hypothesis. It leaves the damage curves, plastic parameter, wall cards, mesh and convergence limits intact. A change to damage timing can still change the load path, peak strains and convergence. The branch switch can remain nonsmooth.

R. Faria, J. Oliver and M. Cervera, [“A strain-based plastic viscous-damage model for massive concrete structures”](https://cervera.rmee.upc.edu/papers/1998-IJSS-strain-based.pdf#page=7), *International Journal of Solids and Structures* 35(14), 1533–1558 (1998), [DOI 10.1016/S0020-7683(97)00119-4](https://doi.org/10.1016/S0020-7683(97)00119-4), p. 1539, Eqs. 25–27, describes the plastic flow assumption and the role of β. The paper's Fig. 4, p. 1547 is a different concrete example. The paper supplies no project M45 test or implementation patch. The [OpenSees manual §3.1.9.28](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html) specifies the argument order. Its four defaults are software defaults. Use the project's separate fitted cards and native coupon checks.

## Rebuild

The [Windows workflow](../../.github/workflows/wall-research.yml) applies [wall_source.py](wall_source.py) to a disposable checkout of the pinned revision. Both upstream revision and original material blob must match. It builds and smoke tests a separate binary and logs the source, Python module and Intel DLL hashes. Retention is one day. The [runtime guide](wall_runtime.py.md) covers isolation. No project inputs enter the build.

Build recipe adapted from the [upstream Windows job](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/.github/workflows/build_cmake.yml). Only the research branch and the two listed build inputs trigger this job. Review upstream license and Intel installer terms before reproducing it.
