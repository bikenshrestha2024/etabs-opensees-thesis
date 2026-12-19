# Check the signed axial convention

Use OpenSeesPy in a fresh process with a free horizontal mass attached to an inclined two-node link. Compare the measured basic force against global end force and a separate RK4 integration of the series equation driven by the same endpoint velocities. Two seconds at 2.5 ms include reversal. Each reference step uses 16 subintervals. Check nonnegative dissipation and displacement consistency. This comparison tests the implementation and sign convention. Prototype behavior needs separate evidence.

See [M6 workflow](M6.md) for reproduction instructions and limitations.
