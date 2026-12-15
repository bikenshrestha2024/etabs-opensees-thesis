# NBC 105:2025 Section 8 desktop review

The converter NBC menu, linked Studio workbench and both Studio Analysis selectors launch the same review. The converter's Linear Time History controls provide a shortcut beside the run inputs.

- **Model** checks declared 3D and linear scope, site spectrum compatibility, §5.2 gravity, P–Delta, inherent torsion, the 5% damping ceiling and foundation conditions for below-grade structures.
- **Ground motions** uses the §9.3.2 helpers for the minimum pair count, XY/YX runs, shared scale factor, scaling period windows and upper integration step.
- **Accepted responses** takes one envelope magnitude per completed pair for the same response. The default declared project suite is eight pairs. The displayed statistic is marked partial if the accepted count is smaller. Exactly seven requires interpretation.
- **Member strength** divides the signed final elastic action by the entered reviewed ULS ductility factor Rμ.
- **Code reference** links to printed pages 42–43 (PDF pages 65–66).

The checks use reviewer-entered evidence. Verify model parameters, motion compatibility, completed duration and convergence in the native inputs and results. The integration uses the existing solver and result linkage.
