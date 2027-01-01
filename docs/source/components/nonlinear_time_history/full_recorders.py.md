# Full NLTHA recorders

[Source](../../../../components/nonlinear_time_history/full_recorders.py) · [Runner](damped_outrigger.py.md) · [Result book](result_book.py.md)

The storey cut uses moments at a common origin, including the element torsion and the signed moment arm of the translational forces. Classify plates separately from concrete slab panels. Preserve the DKGQ end resultants in the signed records. Review [the 550/P36 setup](../../../validation/FLOOR_TRANSFER.md) before interpreting a damped model.

Both levels of the damped-outrigger runner use this one recorder set. It starts after gravity is frozen.

When a nonlinear pier cut has already read the signed global force for a
storey-cut element in this capture, the storey sum uses that same vector.
Other elements are queried directly. The [M6 check](../../../validation/20261224_DAMPED_COST.md)
compares the saved histories against independent reads.

## Peak values of every member

Native [envelope recorders](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html) write the minimum, maximum and absolute peak of each channel, but only when the recorder is removed. `PeakRecorders` therefore removes and restarts them every 100 accepted steps and adds each part to the file. A run that is stopped or killed keeps its peaks up to the last part, at most 100 steps back. `read_peaks` reads one file, also while the run goes on. A file that another program holds open is written at the next save.

| Members | Values |
|---|---|
| Columns and beams | Local end forces. The nonlinear model adds chord rotation, plastic rotation and the section strain and curvature at both ends |
| Bars (designed sections) | Stress and strain of the corner bars at both ends of every column and beam. A `.first_time` file beside it gives the end of the part in which each bar first yielded, so the time is known to within 100 steps, 0.5 s at the usual step |
| Steel braces | Axial force and deformation. The elastic tower gives local end forces |
| Unconfined cover and confined core (designed sections) | Stress and strain of the outer fibres at both ends of every column and beam |
| Walls (nonlinear model) | Shear deformation, curvature and every available panel's strain and stress, both bar directions and both concrete struts |
| Floor slabs | Membrane forces, moments and shear forces per metre at the four integration points of every shell |

The recorder asks each element for a response first and records only what the element returns.

### Room for 509 files

OpenSees on Windows can hold 509 result files open. It skips every later one, and the run goes on. Its warning can even end up inside another result file. The limit belongs to the compiled OpenSees module, and Python cannot raise it. The first set of bars needs 478 to 485 files. The bars of 31 December 2026 have 57 kinds of confined beam concrete instead of 47, and need 558 to 565.

- `OPEN_FILES`: 450 peak files are written by OpenSees. Beyond this number the groups with the fewest members are read by `PeakRecorders.sample` at every accepted step, with the same request. These are about 115 files with 8 beams or fewer, and a read takes about 2 µs.
- `ROOM`: a recorder beyond 500 open files is refused at the start, with the name of its file.
- `-closeOnWrite` of the [envelope recorder](https://github.com/OpenSees/OpenSees/blob/master/SRC/recorder/EnvelopeElementRecorder.cpp) does not help. It closes a file only after the first step, so all files are open at the start.

The names and the channels of the files stay the same. The values that are read also hold the state at the start of the earthquake, one step before a recorder begins. M0 Chi-Chi XY was compared at 0.2475 s with the stopped run, whose 456 files of confined beam concrete came from recorders. The peaks of all 3,300 beams are identical in the files of OpenSees. Among the files that are read, two mirrored beams differ by 0.0016 %, because their largest value is the one at the start.

## Values at every accepted step

| File | Content |
|---|---|
| `Storey_Forces_History.csv` | Shear, axial force and overturning moment of each storey: total, walls, columns, braces, dampers and links |
| `Column_Axial_History.csv` | Axial force of every column with gravity, compression positive |
| `Support_Reaction_History.csv` | Three forces and three moments at each of the 32 physical supports |
| `Coupling_Beam_History.csv` | Shear and mid-span slip of every coupling-beam hinge |
| `Brace_History.csv` | Axial force and extension of every brace. For [buckling braces](buckling_braces.py.md) the extension is the change of distance between the frame joints |
| `Storey_Force_Envelopes.csv` | Peaks of the storey forces with their times, saved with the member peaks |
| `Device_Accepted_Step_History.csv`, `Energy_Balance.csv` | Damper response and energy, written during the run by `LiveTable` |

[Member histories](member_histories.py.md) hold the hysteresis of every member, and [member states](member_states.py.md) say which members yielded.

The building runner has already asked OpenSees for the reactions at each step, so it passes `reactions_ready=True` and they are not computed twice.

`Full_Recorder_Index.json` lists the channels, element tags, source member names, units and signs.

## Storey forces

The cut lies just above the lower floor of a storey. It adds the lower-end forces of every element that starts at that floor and rises above it. Links are the wall-edge connections. Moments are about the plan position of the first floor master and use the undeformed geometry. The gravity state is subtracted, so the values show the earthquake effect only.

Storey 1 is close to the base reaction but not equal to it. The support reaction also holds Rayleigh damping forces, which an element force does not. The sign is opposite to the support reaction of the history file. In a 0.1 s check on M6 the difference was 0.23 % in X and 0.27 % in Y. Under stronger shaking (Kobe XY, six layouts, first 5.8 to 6.6 s) it reached 1.3 to 4.0 % of the peak base shear at single moments. It followed the storey velocity, as a damping force does, and averaged about zero. The peaks differed by 0.2 to 1.3 %.

## Checks

A slab strip under a known pull must return its force per metre and its storey. A two-storey frame with known statics checks the storey shear, moment, axial force and reactions ([test](../../tests/test_full_recorders.py.md)). Peaks saved in parts equal those of one recorder over the whole run, and peaks read step by step equal those of a recorder. On M6, 0.05 s of the nonlinear model gave complete files for 450 columns, 3,300 beams, 72 braces and 3,200 wall elements.

## Recorder audit and stiffness review

New histories request all four section corners at both frame ends and every returned RC panel, including both reinforcement directions. Fibre probes select the nearest matching material, so two probes can represent the same fibre. The index gives local y and z signs, unavailable response groups, devices and hinge IDs. Validate both the index and the data files. A closed recorder can represent a partial earthquake. [OpenSees element recorder](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html).

## Braces and supports, 25 December 2026

- The supports now record MX, MY and MZ beside the three forces. With them the overturning moment at the base can be checked against the storey moments.
- `Brace_Peak_Midspan_Force.out` holds the axial force and the bending at the middle of each buckling brace, where the bend forms.
- `Brace_Peak_Tube_Fibre_*.out` and `Brace_Peak_Rib_Fibre_*.out` hold the peak stress and strain at the edges of the tube and of the welded ribs. They show yielding of the steel, not only the shortening of the brace.
- `Brace_Envelopes.csv` lists the smallest and largest axial force and extension of every brace with their times.
- The two files with the overall axial force and deformation of a truss are no longer requested for buckling braces. A brace made of fibre elements does not answer them, so they were empty.
- [Member energy](member_energy.py.md) adds the work of each member and member kind.
