# Replacement modal basis

Remove the 40 host steel members before the gravity preload. A series Maxwell element offers no sustained static restraint under a relaxed preload. This separate elastic screening approximation uses 96 positive modes. Normalize each against the translational nodal mass, project it onto each signed chord, and check cumulative X and Y participation. The modal basis does not replace the nonlinear time-history solver. Demand.json uses the different steel reference described in modal.py.

See [M6 workflow](M6.md) for reproduction instructions and limitations.
