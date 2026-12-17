# Accepted-step replay for the coupling-beam pilot

[Source](../../../../components/nonlinear_time_history/replay_prefix.py)

`read_replay_prefix` accepts a failed or gracefully interrupted coupling
pilot and an identity from the current solver. It checks the source model,
configuration, EDB, source file hashes, FVD workbook, motion, orientation,
coupling input, target duration and any recorded native solver identity.
The selected attempt can be pinned explicitly. The plan binds the accepted
building history and attempt log by SHA-256. The first continuation
increment is half the last rejected step, or half the nominal time step
for an interruption. The runner compares the built node geometry and
element connectivity fingerprint when the source attempt recorded one.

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

An attempt stopped by the non-finite trial guard can provide a prefix when its archived rejection clock equals the last accepted building history sample. The reader fingerprints the rejection report and caps the first new interval at half the rejected increment. The accepted prefix still requires matching source, model, motion and material inputs. A failed replay can extend the accepted schedule with its newly accepted increments. Its inherited prefix stays SHA-256 bound, and inherited clocks and responses have to agree. After the recorded start of line search, the reconstructed increments retain the 48-iteration limit and the archived algorithm. A live attempt cannot serve as a replay source.
