# Trace the east wall at storey 16

Run `python m6_pier_trace.py 1 10` in One_Metre. Repeat with a different first argument in a fresh process, then compare with 5 ms. The trial uses the YX storey history through 2.74 s. It retains the original Rayleigh settings, shell sections and imposed boundary motion. Each output under Load_Path/E16_Repeats includes the motion hash, actual retries and the strongest observed force discrepancy. The CSV covers the final interval from 1.65 s and earlier discrepancies above 10 kN. Section stresses include mixed shell resultants. Their largest absolute value is only a numerical trace. Interpret components and units separately.

The peak incident panel force need not cause the residual. End-force sums omit damping and inertia. Matching the requested clock does not validate convergence. Preserve all results including inconsistent repeats.
