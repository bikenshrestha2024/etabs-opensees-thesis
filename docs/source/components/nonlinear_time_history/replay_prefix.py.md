# Accepted-step replay for the coupling-beam pilot

[Source](../../../../components/nonlinear_time_history/replay_prefix.py)

`read_replay_prefix` accepts an original failed five-second pilot and an
identity from the current solver. It checks the source model, configuration,
EDB, source file hashes, FVD workbook, motion, orientation and coupling input.
The returned plan binds the building history and worker log by SHA-256 and
derives a smaller first continuation increment from the last recorded failure.

`AcceptedReplayPrefix` starts with the gravity baseline and extracts the
accepted substeps in seconds. It matches non-default algorithms to the worker
log and uses Newton at the nominal interval when the worker did not need to
log a fallback. It rejects inconsistent times and verifies all new committed
clock increments. The Taylor pilot checks roof translation in metres,
drift ratios and the summed support forces in kN before writing each replayed
building sample. These selected response comparisons accompany the fresh
numerical reconstruction of the state.

See the [pilot and continuation guide](taylor_uls_pilot.py.md) for the
CLI, limits of replay, and the native damper rollback reproduction.
