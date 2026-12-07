# Linear time-history review

The workbook for a new manifest-backed linear history run is published directly to `03_EXCEL`. An interrupted save preserves the previous workbook and records an output warning alongside the accepted histories. The results viewer checks the current summary's publication status and workbook hash before opening Excel. The GUI excludes the workbook from presentation copying, and the review ZIP records the published workbook's digest. [Workbook publication guide](../../docs/source/components/linear_time_history/runner_and_gui.py.md#saved-workbook-publication) · [Verification checkpoint](../../engineering/agent_edits/2026-12-07/05-linear-history-workbook-publication.json)

The 7 December 2026 review checked how the GUI and local exporter select and publish a history ZIP. Selecting a canonical run or one of its sections now collects the same run evidence. The exporter verifies the staged ZIP against the manifest before publishing it. [Linear history output guide](../../docs/programs/14_LINEAR_TIME_HISTORY.md) · [Review checkpoint](../../engineering/agent_edits/2026-12-07/05-linear-history-review-publication.json)

The 12 November Kobe XY/YX review recorded 8,188 completed steps in 4 h 32 m 44 s. Its ULS drift screen is preliminary, and directional T1 still needs source-matched modal review. [Kobe timing and period audit](20261112_KOBE_FULL_PAIR_TIMING_DRIFT_AND_PERIOD_AUDIT.md)

**RV-LTH-001:** P0 OPEN_HIGH — short diagnostics versus full records
**RV-LTH-002:** P1 OPEN_HIGH — damping and periods, source states

Observed GUI: NBC adopted X=2.0385674 s, Y=1.9219798 s (shown in ESM), but separate LTH T1 fields blank in previous screenshots. Damping calibration period 1=2.38391394 s, period 2=0.1392422 s; selected viscous damping=5%. These three concept types must remain separately labeled. Source EDB, stiffness modifiers and 3D mass must match the actual LTH run; 'Linear' must mean elastic physical material and compatible PDelta state, not just `algorithm('Linear')` on fiber nonlinear elements.

User's 0.5-s trials for Hector Mine XY/YX and Loma Prieta XY/YX were finite diagnostic runs, **not** the 39.98–45.29-s full-record results. Long-duration results require full motion, original paired component synchronization and unit conversion g×9.80665 in m/s² with no duplicate spectral multiplier.

**Review outputs:** full vs used duration, dt, nsteps, source A/B SHA, X/Y motion swap, eigen/target Rayleigh damping bands, all base/storey shears, corner drift histories, peak/residual displacement and relative/absolute accelerations with units; completed vs truncated flags; side-by-side ETABS LTH comparison only for matching run assumptions. Stop option, GUI scrolling and source-safe per-run ZIP evidence should be Windows-tested.
