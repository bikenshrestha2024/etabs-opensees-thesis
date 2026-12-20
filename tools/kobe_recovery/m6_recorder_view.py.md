# M6 Kobe response recorders

## Start and inspect

From the One_Metre working directory with this source tree on PYTHONPATH, run
`python -B -m tools.kobe_recovery.m6_recorder_view --watch`. Omit
`--watch` for one export. Start one writer after gravity and the first
committed dynamic sample. Then open the Direct response monitor and the
desktop view. The **Recorders** button opens
`M6_Edge_Kobe/Load_Path/Step_Trials/Direct/Recorders.html`.
The existing Evidence and Retry History pages in both linked Studio projects
also expose it. Start the viewer again after adding the writer if the button
is missing. The static page, Recorder_List.js and Records_*.js must stay
together. Keep them private with their solver files. No server is needed.

Select Trial XY, Trial YX, Strict XY or Original YX. Other Direct cutback
variants appear as their Progress receipts arrive. Pick a time, click a
curve or step across individual cutbacks. **Latest** follows the right edge
of the chosen window. The window buttons affect plots, peaks and the exported
CSV. Compare runs has an independent end time. Only exactly matched accepted
times appear in that comparison. Each peak row shows the *simultaneous*
other responses. Original YX used earlier header connections. A duration,
orientation, input, numerical or connection change can confound a comparison.

The writer reads signed OpenSees results without touching the live domain.
It checks the progress receipt and joins every accepted timestamp from
gravity, including cutbacks. Changing one case does not rebuild the other
cases. A torn row, missing series, nonfinite value or clock disagreement
leaves the last complete case visible with a warning. Raw files in Files can
be ahead during an append. Allow one refresh interval after a new commit.
The dashboard reports results only through its printed time. See Live details
for current worker state and any rejected attempts still in recovery.

## Measurement basis

- [Building and support records](m6_building_records.py.md) check 25 master
  histories, ground motion, physical coordinates and all 32 reaction vectors.
  Do not add the 44 connected wall mesh points to the foundation sum.
  Gravity and seismic weight retain their separate model definitions.
  Base shear uses signed support reactions on the structure. Base moments
  include local couples and lever arms about (12, 9, 0) m including gravity.
- The roof and centre translations are relative to the moving support frame.
  The absolute floor accelerations add the matching input component once.
  See [OpenSees UniformExcitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html).
  Signed storey deformation in mm equals 1,000 times the drift ratio times
  storey height in metres. The maximum drift trace is an absolute envelope.
  Never pair a changing governing storey or an unsigned envelope with shear
  as if it were one signed deformation.
- Rigid diaphragm kinematics add −Δθ(y − 9)/h and +Δθ(x − 12)/h to the
  centre X and Y ratios respectively. Edge estimates require confirmed
  diaphragm extrema at each floor, including the arms of this stepped plan.
  They omit local slab flexibility. The drift profile table uses peaks at
  independently identified times. A residual drift evaluation needs a settled
  free-vibration tail. Do not label the last point of shaking as residual.
  See [PEER Tall Buildings Initiative, §4.2.2](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf#page=52).
- Dynamic base shear against roof displacement or one storey deformation
  includes inertia, damping and higher-mode effects. Loop area here is
  unsuitable for calculating physical dissipation. Inspect component
  force–deformation reversals, stiffness changes, strain, and the separate
  energy and free-equation checks. Establish capacities and reinforcement
  independently. For analysis context see [NIST GCR 17-917-46v1](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf).
- [Device records](m6_device_records.py.md) distinguish link and estimated
  piston motion, basic force, integrated link work, stored energy and
  estimated dissipation. Inferred velocity uses the model law. The work
  check uses two calculations on the same histories. Physical sign and
  device capacities remain unqualified.
- [Cut, hinge, strain and solver records](m6_gauge_records.py.md) include
  the accepted wall 405 and 483 quantities, two monitored coupling springs
  and component force and moment imbalance. Those gauges have no gravity
  observation. Never substitute a rejected correction for accepted slip.
  A small [displacement increment](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html)
  does not certify local equilibrium.
- New [Direct trials](m6_direct_trial.py.md) add [100 opening histories](m6_header_records.py.md)
  and [148 member histories](m6_member_history.py.md) to the standard
  set. Each starts at gravity and appends at accepted steps. Earlier jobs
  cannot acquire these files in memory. Use a fresh run for complete
  component histories. No backfill or interpolation is performed.

These are research demands. Neither ETABS comparison quantities nor a
successful solver return establish engineering acceptance.
