# Shared-node replacement modes and damper screen

Stage this adapter next to `edge_modes.py`, `edge_modal.py`, `edge_screen.py` and `m6_checks.py` in the prepared private One_Metre study. Use the project's unoptimized Python 3.12 environment. Run the following commands serially after other large modal jobs have exited. Preserve any previous attempt before choosing a new study.

```powershell
python -B m6_shared_sizing.py verify
python -B m6_shared_sizing.py modes
python -B m6_shared_sizing.py screen
```

The adapter checks the five saved gravity states and source hashes under `M6_Edge_Kobe/Load_Path/SharedGravity/M6`. Only `Load_Path/SharedSizing` receives new results. The source case, running models and motion links stay read-only. The motion catalog is read from the existing M6 layout with identical data and configuration hashes.

The shared connections use the original header nodes. The rebuilt map must match the gravity map byte for byte, with 100 opening hinges, 200 beam halves and zero interpolated connections. The [replacement mode](m6_modes.py.md) procedure removes the 40 host braces while preserving gravity and mass. Its elastic P-Delta basis uses the seismic preload. The five-state gravity comparison used a first-order model. Keep the full 1D+1L state and seismic-weight fractions separate. `Basis.json` records the source, solver residual, period, modal participation and input hashes.

Both [schedules](m6_screen.py.md) use 96 gravity-loaded modes with nonlinear Maxwell forces during the 40.94 s Kobe pair in XY and YX. Group C starts at 6,283 and changes to 5,471 kN/(m/s)^0.40. The other groups remain at 5,471. Each schedule uses 85%, 100% and 115% of nominal coefficient. `Step_Check.csv` compares a second 2.5 ms calculation to each saved 1.25 ms peak, normalized by the larger of the fine peak and 1 kN. `Comparison.json` reports the worst relative difference and group envelopes. The force screen may combine speed and coefficient from different trials. Stroke includes 10 mm allowance. This reduced study does not establish nonlinear building performance, installed hardware fit or code acceptance.

From the repository root run `python -B -m unittest discover -s tests -p test_m6_shared_sizing.py` for the solver-independent header, coefficient and step checks.
