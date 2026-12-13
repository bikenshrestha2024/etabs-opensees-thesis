# Optional beam-plus-hinge lintel wired into the assembly, default off (20261213)
Model: Claude Sonnet 5.5 (session label)
Branch: main (user asked to commit to main)
Files: components/model/lintel_beam_hinge.py (new), components/model/assembly.py (skip the lintel shells and build the option when OPENSEES_LINTEL_BEAM_HINGE is set), components/nonlinear_time_history/damping_regions.py (rigid-link tags excluded from Rayleigh), docs/source/components/model/lintel_beam_hinge.py.md, components/model/README.md, tests/test_lintel_beam_hinge_20261213.py.
Evidence: user answers this session: pier labelling confirmed (P1 left, P2 central, P3 right), bar grade Fe500, and "yes please do" for the beam-plus-hinge option using each lintel's Vu. One-lintel build and deflection run in OpenSeesPy; 100 lintels planned with Vn = Vu/0.87.
Limits: default unchanged (200 shell panels). No full-building run, mass, period or convergence check with the option on. Spandrel-to-bay map assumed; angle 33 degrees assumed. Not acceptance; readiness flags untouched.
Update (same day): user confirmed the spandrel-to-bay map S1..S4 = W21, W22, W37, W42. GUI: components/nonlinear_time_history/runner_and_gui.py gained a "Lintel model" dropdown and a preview button; lintel_model config key sets OPENSEES_LINTEL_BEAM_HINGE before the model script runs. Default stays shell panels.
