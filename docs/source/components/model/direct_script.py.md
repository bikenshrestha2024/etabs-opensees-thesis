# Plain OpenSeesPy script of a building

[Source](../../../../components/model/direct_script.py) · [Test](../../tests/test_direct_script.py.md) · [Building runner](../nonlinear_time_history/building_exploratory.py.md) · [Results tab](../ui/studio_results.py.md)

Every nonlinear building run writes `Direct_OpenSeesPy_Model.py` into its folder `NONLINEAR_RC/XY`, just before the first earthquake step. The file is one plain OpenSeesPy script. It holds every node, mesh shell, wall element, beam, column, brace, damper, material, section, support, mass, load, damping factor and ground acceleration as a direct command. It imports only `csv`, `sys` and `openseespy.opensees`.

The commands are recorded while the run sends them to OpenSees. The script is therefore the model that was analysed, not a second translation of ETABS. Numbers keep all their digits.

## Use it

| Command | Does |
|---|---|
| `python Direct_OpenSeesPy_Model.py 0` | Builds the model, applies gravity and prints the node count, element count and vertical reaction |
| `python Direct_OpenSeesPy_Model.py 1.5` | Runs the first 1.5 s |
| `python Direct_OpenSeesPy_Model.py` | Runs the whole record |

The floor displacements and rotations go to `Direct_OpenSeesPy_Model_floors.csv`. They count from the position after gravity, like those of the project's run. For all other recorders, checks and reports use the [project's run](../nonlinear_time_history/damped_outrigger.py.md).

To get a script without a full run, start a short trial, for example `--duration 0.005`. The script always holds the full record.

In the main GUI or either Studio, open **Reports & sources**. The newest script of each layout is in the upper table. **Open** shows it as text.

## What differs from the project's run

| Item | In the script |
|---|---|
| Equation solver | `UmfPack`, which comes with OpenSeesPy. The project's run uses PARDISO through `PythonSparse`. Both solve the same equations, so results differ only by rounding |
| Failed step | Halved up to five times, with the same iteration methods as the project's run |
| Tolerance | The same |
| Results | Floor displacements only |

Commands that only read results are left out. The check of the damping forces sets node speeds and puts them back, so those lines are left out too.

A run never stops because of the script. If the file cannot be written, the run prints `[DIRECT SCRIPT ERROR]` and goes on.

The script holds the geometry of the building and the ground motion. It stays in the case folder and is not published.

## Check on M6

On 24 December 2026 the script of the M6 building ran alone, without any file of this project, for the first 0.1 s of the Kobe pair (20 steps).

| Compared | Script alone | Project's run |
|---|---|---|
| Nodes and elements | 11,713 and 15,378 | 11,713 and 15,378 |
| Vertical reaction under gravity | 277,767.3 kN | 277,767.3 kN |
| Displacement of all 25 floors | Largest difference 1 × 10⁻¹⁰ of the peak | |

This part of the record is still elastic. The test frame covers yielding.

## Commands and their documentation

The commands follow the [OpenSeesPy documentation](https://openseespydoc.readthedocs.io/en/latest/).

| Part | Commands |
|---|---|
| Nodes, supports, floors | [`node`](https://openseespydoc.readthedocs.io/en/latest/src/node.html), [`fix`](https://openseespydoc.readthedocs.io/en/latest/src/fix.html), [`mass`](https://openseespydoc.readthedocs.io/en/latest/src/mass.html), [`rigidDiaphragm`](https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html) |
| Slab mesh | [`ShellMITC4`](https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html), one command for each mesh shell |
| Beams, columns, braces | [`forceBeamColumn`](https://openseespydoc.readthedocs.io/en/latest/src/ForceBeamColumn.html), [`corotTruss`](https://openseespydoc.readthedocs.io/en/latest/src/corotTruss.html) |
| Dampers | [`twoNodeLink`](https://openseespydoc.readthedocs.io/en/latest/src/twoNodeLink.html) with [`ViscousDamper`](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) |
| Walls | [`E_SFI_MVLEM_3D`](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html) with [`FSAM`](https://openseespydoc.readthedocs.io/en/latest/src/FSAM.html). OpenSeesPy runs this element, but only the OpenSees documentation describes it |
| Tie of a coupling beam to the wall beside it | [`ASDEmbeddedNodeElement`](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDEmbeddedNodeElement.html), also described only in the OpenSees documentation |
| Damping | [`setElementRayleighDampingFactors`](https://openseespydoc.readthedocs.io/en/latest/src/setElementRayleighDampingFactors.html), [`region`](https://openseespydoc.readthedocs.io/en/latest/src/region.html) |
| Earthquake | [`UniformExcitation`](https://openseespydoc.readthedocs.io/en/latest/src/uniformExcitation.html) with a [`Path`](https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html) series |

The command [`block2D`](https://openseespydoc.readthedocs.io/en/latest/src/block2D.html) makes regular meshes. It is not used, because the slab mesh follows the ETABS mesh points.
