# Native damper replay for the Kobe layout screen

[layout_replay.py](layout_replay.py) compares the nominal [screen](layout_screen.py) against a separate native OpenSees implementation of the Maxwell link for both Kobe assignments through 40.94 s. The screen supplies all terminal motions. Its 96 elastic modes, connection kinematics and ground motion remain shared assumptions. No native forces feed back into the building. This test cannot establish full nonlinear building response, placement optimality, device capacity, or qualification for construction.

## Run one layout

Use a fresh process in the private One_Metre study folder. Set `PYTHONPATH` to the matching checkout and use the project Python with NumPy, Numba, psutil and OpenSeesPy. Keep other processes separate because the native replay wipes its own OpenSees domain. Both completed Kobe receipts, the corresponding basis and its model data must already exist.

```powershell
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:NUMBA_NUM_THREADS = "1"
python -B -m tools.kobe_recovery.layout_replay --layout M6
```

Choose `M2` or `M4` for 20 links at storey 13, or `M6` for 40 links split equally between storeys 13 and 25. The tool checks for at least 1 GiB available before reconstruction. It stages both assignments and the transient JIT cache inside `Layouts_Study/Replay`, then publishes only to an unused layout directory. Use a separate study copy for a repeat. Portable arithmetic and input checks run from the checkout with `python -m pytest -q tests/test_layout_replay.py` without importing OpenSees.

## Reconstruct and replay

1. Validate the saved screen identity and artifact hashes, mode count, elevations and participation, link plan and basis model hash. Check the ordered endpoint geometry directly in the basis model. Each chord spans 6 m horizontally and 3.8 m vertically.
2. Recompute the nominal [RK4 solution](layout_kernel.py) with the same basis, linearly interpolating the accelerations at 1.25 ms so every internal step is retained. Project displacement and velocity separately through the axial modal rows. Check the saved 4,095 time, force, link and piston ordinates per link at 10 ms with absolute tolerance 10⁻⁸ in their recorded units. Check peak force, piston stroke, piston speed and dissipated work against the nominal device table within 10⁻⁷. The nominal assignment is uniform even where a source card has a different coefficient.
3. Reuse [the native clock driver](m6_fvd_clock.py) and the project [material factory](../../components/sections/devices.py) for independent one-dimensional links with zero gap, K = 362,478.461044 kN/m, Cd = 5,471 kN/(m/s)⁰·⁴ and exponent 0.4. Each material receives the **total link** displacement and velocity through separate prescribed paths. The driver checks both imposed signals within 10⁻⁹ in m and m/s. Replay from rest at 2.5 ms and 1.25 ms, sampling every other point or every point of the same reference trajectory. The native integrator retains its project defaults.
4. Compute each maximum absolute difference from signed native and screen forces at identical times, normalized by that link’s sampled reference peak. Record the signed difference as native minus reference at its largest magnitude. Piston travel follows link displacement minus force divided by K, so the piston comparison depends directly on the force comparison. Estimate native dissipated work from trapezoidal terminal power integration minus the change in F²/(2K). Compare with the RK4 dashpot work in kJ. The difference includes quadrature error.
5. Compare the two native clocks against the same fine reference restricted to the 16,377 common samples. Count links with a smaller maximum absolute force discrepancy after halving the step. This is a refinement observation over two step sizes. No convergence order or engineering acceptance threshold is inferred.

## Results and links

The first completed OpenSees 3.8.0 checks gave these worst per-link percentages over the full 32,753-point fine replay. The absolute force columns compare only the shared times.

| Layout | Assignment | Coarse kN | Fine kN | Force % | Piston % | Work % | Improved |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M2 | XY | 0.22074 | 0.05518 | 0.002645 | 0.000546 | 0.000115 | 20/20 |
| M2 | YX | 0.20656 | 0.05163 | 0.002541 | 0.000563 | 0.000112 | 20/20 |
| M4 | XY | 0.18934 | 0.04733 | 0.002242 | 0.000486 | 0.000128 | 20/20 |
| M4 | YX | 0.17661 | 0.04415 | 0.002143 | 0.000515 | 0.000138 | 20/20 |

From the comparison page use only `Replay/<layout>/Summary.json` and `Replay/<layout>/Links.csv` for the selected layout. Summary schema 1 binds the CSV via `links_sha256` and the input receipts via `cases.XY.receipt_sha256` and `cases.YX.receipt_sha256`. Each assignment includes `identity`, `reconstruction_abs`, `coarse`, `fine` and `common_knots`. Check the layout, event, receipt identities and CSV digest before displaying results. The CSV has one row per assignment, step and link. An absent summary means the paired verification is unavailable.
