# Full NLTHA recorders

[Source](../../../../components/nonlinear_time_history/full_recorders.py) · [Runner](damped_outrigger.py.md) · [Result book](result_book.py.md)

Both levels of the damped-outrigger runner use this one recorder set. It starts after gravity is frozen.

## Peak values of every member

Native [envelope recorders](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html) write the minimum, maximum and absolute peak of each channel when the run ends. `read_peaks` reads one file.

| Members | Values |
|---|---|
| Columns and beams | Local end forces. The nonlinear model adds chord rotation, plastic rotation and the section strain and curvature at both ends |
| Steel braces | Axial force and deformation. The elastic tower gives local end forces |
| Walls (nonlinear model) | Shear deformation, curvature, and the strain and stress of the first and last panel |

The recorder asks each element for a response first and records only what the element returns.

## Values at every accepted step

| File | Content |
|---|---|
| `Storey_Forces_History.csv` | Shear, axial force and overturning moment of each storey: total, walls, columns, braces, dampers and links |
| `Column_Axial_History.csv` | Axial force of every column with gravity, compression positive |
| `Support_Reaction_History.csv` | Forces at the 32 physical supports |
| `Coupling_Beam_History.csv` | Shear and mid-span slip of every coupling-beam hinge |
| `Brace_History.csv` | Axial force and extension of every brace. For [buckling braces](buckling_braces.py.md) the extension is the change of distance between the frame joints |
| `Storey_Force_Envelopes.csv` | Peaks of the storey forces with their times |

The building runner has already asked OpenSees for the reactions at each step, so it passes `reactions_ready=True` and they are not computed twice.

`Full_Recorder_Index.json` lists the channels, element tags, source member names, units and signs.

## Storey forces

The cut lies just above the lower floor of a storey. It adds the lower-end forces of every element that starts at that floor and rises above it. Links are the wall-edge connections. Moments are about the plan position of the first floor master and use the undeformed geometry. The gravity state is subtracted, so the values show the earthquake effect only.

Storey 1 is close to the base reaction but not equal to it. The support reaction also holds Rayleigh damping forces, which an element force does not. The sign is opposite to the support reaction of the history file. In a 0.1 s check on M6 the difference was 0.23 % in X and 0.27 % in Y.

## Checks

A two-storey frame with known statics checks the storey shear, moment, axial force and reactions ([test](../../tests/test_full_recorders.py.md)). On M6, 0.05 s of the nonlinear model gave complete files for 450 columns, 3,300 beams, 72 braces and 3,200 wall elements.
