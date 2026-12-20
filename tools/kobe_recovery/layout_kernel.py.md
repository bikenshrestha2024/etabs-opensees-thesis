# Coupled modal equations

Use [layout_screen](layout_screen.py.md) to validate inputs before calling the kernel. The acceleration histories are simultaneous X and Y components in m/s², with piecewise linear interpolation. The spatial model is elastic after preload. Each Maxwell device couples to all retained modes.

For generalized motion q, modal participation Γ, diagonal circular frequencies Ω, damper projection P and link force F, the equations are

    q″ = −Ω²q − 2ζΩq′ − Γ ag − Pᵀ F
    v_p = sign(F) (|F| / C_d)^2.5
    F′ = K (P q′ − v_p)

The inverse exponent is valid for α = 0.40 only. The spring and dashpot act in series. See the [OpenSeesPy ViscousDamper definition, §4.14.5.4](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html). The screen implements separate fourth-order Runge–Kutta integration, with the [native replay](layout_replay.py.md) as a prescribed-motion control.

Start at zero incremental motion and zero device force. Integrate the input power, modal damping and dashpot work at stage weights. Compare input with the sum of kinetic, elastic modal, spring, viscous and dashpot terms after each internal step. The normalized imbalance uses peak absolute cumulative input. This numerical check shares states with the integrator and cannot establish local force equilibrium. Structural output is sampled on the registered clock. Link envelopes also include internal steps. The code uses Numba without fast-math. Headless CI pins a version compatible with the CI NumPy release. The private run used Python 3.12, Numba 0.67.0, NumPy 2.5.3 and OpenSees 3.8.0.
