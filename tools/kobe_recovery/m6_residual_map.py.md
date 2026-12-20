# Signed equation residuals

Run `python m6_residual_map.py M6_Edge_Kobe --watch` in the private One_Metre directory. The Windows GUI and both Studio projects link the load path review and its accepted-equation map. The watcher updates Load_Path/Residuals.html and separate CSV files at 90 second intervals. Omit --watch for a snapshot. Closing the map does not affect the native solver.

Each accepted step from the shared-node and compression-fit runs carries the maximum absolute independent translational and rotational right-hand-side entries. Preserve their signs, equation owners and units. Reject owners that are constrained, unmapped or incompatible with the recorded absolute peak or group norm. The CSV pairs these locations with the same step's displacement correction norm, base Fz at wall 405, its lower jamb strain and coupling spring 474 shear. They describe one simultaneous state. They are not a check of the standalone strength of a member.

The table ranks distinct node and axis pairs by the largest value for which that pair led its group. Intermediate nonleading entries are absent. A missing node in the map does not establish a zero residual. For rejected steps use the correction log instead. The original interpolated attachment histories have no peak owner column and stay out of this view.

At 2.14 s in shared XY, node 125 at the wall 405 and 429 intersection with header 474 and the slab had a signed vertical RHS of −2.20218 kN. The same step had wall 405 base Fz −1,874.85 kN, lower-jamb strain +0.000105133 and coupling-spring shear −750.62 kN. These are interim values. At 2.15 s the peak owner moved to node 133. Read the map with [the joint force view](m6_corner_view.py.md).
