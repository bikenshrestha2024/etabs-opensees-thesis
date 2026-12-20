# Fitted Kobe live review

Use `python -B -m tools.kobe_recovery.m6_fitted_review --watch` from One_Metre to refresh Fitted_Kobe/Cube.html every 30 seconds. Omit the flag for a single snapshot. The reader exits on terminal worker statuses or 30 minutes without progress. It has no solver controls. [Source](m6_fitted_review.py) · [Desktop view](m6_fitted_tab.py.md) · [Run guide](m6_fitted_kobe.py.md)

The reader checks case, orientation, mesh inventory, card digest, test limits, coupon targets, accepted clocks and completed lines. A missing or mismatched receipt suppresses the affected plots. The HTML publication uses a temporary file. The plot series end at the most recent matching accepted step. Reload to see a refreshed snapshot. The time series and base shear versus roof displacement show structural response, including inertia and damping. They cannot uniquely identify yielding. The floor recorder retains signed drift. The global drift history shows absolute maxima. Compare common intervals only.

Run the tests in the analysis environment with M6_CUBE_REVIEW pointing to Fitted_Kobe. The optional [private cross-check](../../tests/test_m6_fitted_kobe.py) recomputes base shear from the 32 simultaneous reactions, drift from adjacent storey displacements divided by 3.8 m, and the roof from floor 25. It also checks 40 distinct FVD records at each accepted time. This tests aggregation independently of the display. It does not qualify the devices or validate the physical solver.

When available, the cube review links the [native batch](layout_queue.py.md) and the [joint recovery study](m6_joint_recovery.py.md). Previously started watchers pick up newly registered links on restart.

A per-case `Stopped.json` records the SHA-256 of the untouched `Progress.json` under `progress_sha256`. A matching stop notice keeps the last verified series visible as stopped and ends watching after both cases are terminal. A changed receipt with a stale notice suppresses the series. The [stress reassembly report](m6_joint_reform.py.md) documents the separate isolated test.

**Stress checks** links to the [shared offline report](m6_direct_view.py.md#stress-checks). The viewer, batch and fitted trial pages use one path check, which skips missing, empty and redirected reports. When a trial has corresponding scan files, its recorder list includes both histories, the node inventory, and any wall or coupling events.
