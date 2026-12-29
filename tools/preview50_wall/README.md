# Preview50 wall section recovery

| File | Purpose |
| --- | --- |
| [recover.py](recover.py) | Read completed independent building MRSM cases and produce a separate table of planar wall cuts. |
| [trial_ifc.py](trial_ifc.py) | Export the Trial F beam sections to seven separate Revit coordination files. |
| [gorkha.py](gorkha.py) | Check the P36 M5 Gorkha XY lower storey 2 cut at the recorded peak and the available signed samples. |

Run from the repository root in the project Python environment with NumPy and psutil.
Choose a fresh output directory outside the native study. The commands reproduce the
Review 32 selections. The second command uses the independent M6 ULS results only.

```powershell
python tools/preview50_wall/recover.py ../outputs/Study28/Preview50 ../outputs/Study32/Wall M0 M1 M5
python tools/preview50_wall/recover.py ../outputs/Study28/Preview50 ../outputs/Study32/Wall/M6_ULS M6 --states ULS
python -m pytest -q tests/test_preview50_wall.py
```

## Interpretation

The [original recorder](../../components/shared/component_transfer.py) classifies a wall
using the ordered nodes of each exported cell. Split centre-wall cells have new end nodes,
so the independent building analyses group them under `SHELLMITC4` and omit P2.1 from
the named wall lines. On the other eight lines both the concrete shell and its coincident
steel shell contribute the gross thickness to the recorded area and inertia.

The tool checks the model and configuration against the build receipt. It reads connectivity
from the 32-support full D + L gravity state and verifies the same ordered shell nodes in
each spectrum. No gravity forces enter these results. The tool requires exactly one plate
per concrete strip, continuous coverage and the known Preview50 classification at every
cut. It rejects an already corrected input. A 6 m line has 3.60 m² gross area and 10.80 m⁴
gross in-plane inertia. With 55 mm steel its 0.33 m² plate leaves 3.27 m² concrete.

For P2.1 the verified shell family is centred on (12, 9) m. Its signed modal Fz, Fy and
−Mx give N, in-plane V and M. The other lines use signed modal pier forces. Component
sums are checked before combining modes. The tool computes each envelope as
`force_scale × sqrt(vᵀ ρ v)` using all 96 saved modes and verifies the original force
magnitudes. The other eight lines retain their original forces. No correction factor
is applied to them.

* **WallLines.csv** contains 450 rows per layout and limit state, covering nine lines,
  25 storeys and both faces. Each force in kN or moment in kN m has its own governing
  direction and eccentricity among the six spectra. The maxima need not occur together.
* **Sources.csv** records SHA-256 values for each selected case and its supporting data.

These independent spectra cover the paired wall shells. Connector actions remain in
their separate family. Gross geometric inertia is unsuitable for inferring constitutive
stress sharing. The tool omits end stresses, design ratios and material-specific force
splits. It leaves the native recorder, aggregate pierced-wall groups, foundation
combinations and nonlinear histories unchanged. A validated nonlinear interaction
check still needs simultaneous forces and evidence of load transfer.

## Trial F coordination exports

Run from the repository root. Use a fresh destination. Keep the original
`IFC.csv` with the seven Preview50 files and `Done.csv` beside the schedule.

```powershell
python -B tools/preview50_wall/trial_ifc.py ../outputs/Study28/AssignmentIFC ../outputs/Study32/Revised/M5/Schedule.csv ../outputs/Study32/IFC
```

The tool reproduces the archived Preview50 IFC geometry with the
[Study 28 writer](../../docs/validation/20261229_TAPER28/Study28/ifc28.py)
before exporting a separate trial. It checks the trial F rows of the M5 schedule
and applies that common geometry to all seven layouts. The 184 zones correspond
to 66 physical beams. At storeys 13 and 25, 28 receivers each become 1,250 ×
1,250 mm. Plan axes and top elevations stay fixed. Ten other beams have
reinforcement changes only. Their external dimensions stay at 650 × 1,050 mm.
The original plate schedule, paired concrete faces, CHS tubes and FVD axes remain
in place. Trial F has new GlobalIds. The IFC timestamp follows the schedule file's
modification time, so copied inputs with different timestamps change the file hashes.

Link one `TrialF_M*.ifc` at a time in Revit using the common origin. In
`BeamMap.csv`, use `layout` and `ifc_tag` together, or use the unique
`global_id`. A value of 1 in `geometry_changed` identifies each resized beam.
`IFC.csv` contains the product counts and source digests. `Hashes.csv` gives
byte counts and SHA-256 values for the seven IFCs and both registers.

These are coordination solids only. The exports omit reinforcing bars, connection
details and clearances. They provide no analysis results, clash clearance,
fabrication quantities or design approval.

## Review 33

Run `python -B tools/preview50_wall/gorkha.py ../outputs ../outputs/Study33/Wall` with a fresh output directory. The script checks the accepted-step clock and the saved member clock separately. At the governing step the signed tuple is missing. The independent component envelopes bound the shear split because link shear is zero. Interaction bounds use independent axial and bending extremes. A ratio above one on a project reference requires follow-up. The signed residual does not determine the physical interface strength.

## Review 36 • Simultaneous wall actions

`python -B -m tools.preview50_wall.coverage ../outputs <fresh-folder>` reconciles the M5 Gorkha XY accepted clock, eight envelope checks, 375 pier cuts and all available signed samples. A missing peak sample stays unknown. The signed difference between total and plate includes any link action.

`step_cuts.Recorder` is an isolated prototype for a future runtime. It takes the bound job, external input digest, native pier object and fresh force cache at state zero and every accepted sample. It stores six signed components each for total, plate, concrete and links. Record once after the pier sample, independently of the slower member recorder. Pin the returned receipt digest outside the run. `step_cuts.verify` needs that digest, the independent accepted clock and native section envelopes. Never use an unrelated cache, a rejected step, or an interpolated peak. The synthetic tests cover round trips and rejection paths. Native integration, an independently verified solver trace and a new run identity remain required.

## Matched plate trials

The offline recorder also distinguishes U55R39 (55 mm throughout), C36R40 (36 mm throughout) and L5R40 (55 mm on storeys 1–5, then 36 mm). Each requires its own study prefix, 25-entry plate_schedule_mm, frame_sha256, motion_x_sha256 and motion_y_sha256 in addition to the model, configuration and input digests. An isolated caller must match these fields to the actual analysis and bind the recorder to each accepted state. No dispatcher or live recorder changes are enabled here. Synthetic tests validate storage only.
