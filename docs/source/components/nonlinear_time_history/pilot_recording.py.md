# Accepted-state recorders for the damped-outrigger pilot

[Source](../../../../components/nonlinear_time_history/pilot_recording.py)

The native full-domain pilot calls the samplers after the frozen-gravity
baseline and after every committed transient state, including recovery
substeps. The results share the recorded native time. Time is in seconds.
The model basis is kN, m and s.

| Output | Contents |
|---|---|
| `Ground_Acceleration.csv` | Applied ground acceleration along both global axes, including the native Path factor and current time |
| `Storey_Centre_History.csv` | Diaphragm master positions, gravity-relative horizontal translation and rotation, relative velocity, relative and absolute acceleration, center drift ratio and interstorey twist |
| `Physical_32_Common_Origin.csv` | Resultant forces and moments for the same 32 supports, at the base elevation and global X = Y = 0 |
| `Edge_Drift.csv` | Five-second checks record gravity-relative X and Y drift at extreme, aligned diaphragm slave joints. The first-storey reference is the fixed ground plane. |
| `Maxwell_Device_History.csv` | Signed force and terminal motion, reconstructed piston travel and velocity, power, dissipated energy, spring energy change, terminal work and closure residual |
| `Damper_End_Actions.csv` | Native global forces and moments at both link ends, with element and node identifiers |
| `Component_Accepted_History.csv` and accompanying coverage and envelope | Source-mapped frame and wall histories around the device attachments and wall base |
| `Energy_Balance.csv` and `Energy_Balance.json` | Optional full-domain input, gravity, kinetic, Rayleigh, structural and device work and numerical closure |
| `Pilot_Recorder_Coverage.json` | Selected channel basis, counts, scope limits and optional closure summary |
| `Kobe_History_Synchronization.json` | Accepted endpoint and sample count, prescribed grid count, and the native identities of the 32 foundations and 40 links in a completed Kobe coupling run |

The component recorder resolves solver tags through the attempt's assembled element map and uses native node connectivity. This remains valid after coupling-beam replacements and wall mesh subdivision change the generated tag sequence. The coverage file labels this mapping basis `ASSEMBLED_ELEMENT_MAP`. The wall channel excludes native spandrel replacement elements. Check older component histories against the saved native map before using their member-level source labels.

The Kobe completion check reads the three primary CSV files together. It
requires the gravity baseline, every prescribed endpoint and any accepted
substeps in increasing time order. At each sample the two inventory files
must carry the identical clock and every expected tag exactly once. The
building values, six components per support and three device response
channels must be finite. This streams one time group from each inventory
file and supports independent checks of older results using their saved
support and device inventories. Additive output leaves existing saved
results and the OpenSees model unchanged.

Absolute translational acceleration under UniformExcitation adds the applied
ground acceleration to the recorded relative acceleration. Storey drift
is measured between diaphragm masters. Perimeter drift and local deck
deformation need their own station histories. The final time is the endpoint
of the record. A residual-drift check needs a verified settling interval.

A gap-free Maxwell link has the elastic spring in series with the nonlinear
dashpot. Piston travel is the terminal displacement change minus the spring
displacement change. Piston velocity follows the signed force law. Accepted
sample intervals are integrated by trapezoidal quadrature. Check force and
displacement sign with a coupon before interpreting their work. The
full-domain optional balance reports **total device work**, including spring
storage. The reconstructed dashpot work is the irreversible device component.
For nonuniform excitation or a gap or parallel element model, use its own
coordinates, force law and recorder basis.

Each member retains the source-confirmed role. If the role map has generic
braces, the coverage identifies absent named categories. Connection capacity,
wall yielding, damper seal temperature and cyclic qualification need separate
project evidence. The full-energy recorder adds per-step domain queries and
is selectable for runs that need that diagnostic.

[OpenSees Node recorder](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/NodeRecorder.html) ·
[OpenSees UniformExcitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html) ·
[OpenSees twoNodeLink](https://openseespydoc.readthedocs.io/en/latest/src/twoNodeLink.html) ·
[OpenSees Maxwell material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html) ·
[Signed force law, Eq. 5](https://doi.org/10.3390/buildings16040711)

## Direct Kobe runs for the seven outrigger layouts

The native runner uses `checked_path_pair` to install the two registered horizontal
records. Each series contains the initial zero and every acceleration through
the requested time. Ground acceleration in g is converted once by the recorded
factor in m/s² per g. A shortened series can return zero at its last sample
because of time rounding. The
[OpenSeesPy Path documentation](https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html)
describes this behavior and the `-useLast` setting. The checker also enforces
the requested end time. It compares native UniformExcitation factors with
linear interpolation of each source component at every accepted step, with
absolute tolerance 1e-8 m/s² and relative tolerance 1e-9. The native body
response is relative to the ground. Each absolute floor acceleration adds
the corresponding ground component once.

`kobe_step_targets` schedules the 4,094 intervals of this 40.94 s research
record. It preserves every 0.01 s original sample. The intervals ending at
2.46 and 3.30 s have four equal substeps. The following interval includes
ten 250 µs steps to 3.3025 s and three steps to 3.31 s. The optional retry
refines the local interval around a solver rejection, including 125 µs steps
inside the 250 µs window where those intervals overlap. Each new run starts
from its own frozen gravity solution. These are diagnostic choices. Check
time-step sensitivity at common accepted times before interpreting demands.

`LayoutHistory` writes new files per attempt. Each accepted batch contains
the applied pair, floor-centre responses, 32 recovered foundation actions,
roof displacements and maximum absolute centre drift in each direction.
Device rows contain the end displacement, velocity and signed force. No
device rows are needed in M0, M1, M3 or M5. M2 and M4 each require 20
devices and M6 requires 40. The caller supplies the verified solver tags.
Pass the actual floor master tags to `verify_kobe_histories` to check the
additional ground and storey files. It checks the zero-time state, prescribed
samples, adaptive steps, tag inventories and finite fields. A terminal
completion check must also reconcile the energy history with the full record.
A convergence flag alone does not establish acceptable force balance, mesh
independence, equipment qualification or compliance with NBC 105:2025 §9.3.
