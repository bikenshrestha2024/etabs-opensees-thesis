# OpenSees database save/restore as a restart route: not usable for this model

Date 2026-12-11. Question: can a nonlinear time-history replay resume from a saved state, instead of repeating about 65 minutes to reach 2.5 s?

## Test (diagnostic wrapper, runner and model unchanged)

The YX baseline (11,097 nodes, 14,262 elements, `nonlinear_walls` on) was run to its first transient steps (t = 0.05 s). Then `ops.database('File', ...)` and `ops.save(1)` ran, three more steps were taken for reference, the domain was wiped, and `ops.restore(1)` was called.

| Step | Result |
|---|---|
| `save` | Completed, no error. 173 s, about 2.5 GB of database files (one vector file alone 1.8 GB). |
| `restore` after `wipe` | **Failed**: `FE_Datastore::restoreState - domain failed to recvSelf`, then `database failed to restore state`. |
| Comparison of next steps | Not possible, because the restore failed. |

## Reading

At least one element, material or load-pattern class in this model does not implement `recvSelf` in the installed OpenSees build, so the native database cannot rebuild the domain. Which class it is was not identified (the message does not name it). Fixing it would need a change inside OpenSees itself, which is outside this repository. A saved database also cannot be trusted as a restart even where save succeeds.

## What is not a valid substitute

Rebuilding the model and setting saved nodal displacements and velocities would restart with fresh material history (fibre, wall and damper states) and would be an elastic-history restart, not a continuation. It must not be reported as one.

## Options left (not implemented)

1. Speed per step: about 17 s of solver time per 0.01 to 0.05 s step on 38,040 equations. Profile where that goes (wall panels, fibre sections, damper devices, linear solver) before changing anything.
2. Run long records on the Windows machine overnight, with the existing guarded headless runner.
3. For diagnosing a failure at a known time, a smaller model that reproduces the failure, built and checked against the full model.

Status: restart feature **not available**; no code was added to the runner.
