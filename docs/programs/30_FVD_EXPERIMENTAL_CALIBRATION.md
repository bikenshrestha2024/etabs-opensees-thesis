# 30 — Fluid viscous damper experimental calibration

This is a **measured-data fitting pipeline**. It is intentionally disabled when no laboratory/manufacturer time-history data are available. The existing material catalog includes example K/Cd/alpha inputs, not device-specific experimental force loops.

Prepare a CSV with exact columns time_s, displacement_m, force_kN and optionally velocity_m_s. Minimum 40 chronological observations, finite values, time starting at zero, units kN–m–s. It is better to include multiple displacement amplitudes and frequencies and independent test cycles.

Run from Spyder-compatible repository root:

    python 09_CALIBRATE_FVD_FROM_TEST.py "D:/Thesis/FVD_Test/measured.csv" --output "D:/Thesis/FVD_Test/Calibrated"

The launcher checks both output paths before fitting. It rejects `FVD_Measured_vs_Maxwell.csv` or `FVD_Calibration_Report.json` if either path identifies the measured input file.

The script solves the Maxwell equation dF/dt=K*(v-sign(F)*(|F|/Cd)^(1/alpha)) with SciPy's Radau integrator and fits K, Cd and alpha by least squares. The training interval must contain measurable displacement and force variation. When velocities are inferred, the training derivatives use only training samples. The script selects the converged load-cell sign using training RMSE and then reports the error on the remaining samples.

**Limitations:** The split is time-based within ONE test, not independent experimental validation. K/Cd/alpha are often non-identifiable from one frequency/amplitude; compare independent load cycles and mechanical capacities. The model fitted to actual displacement and total force may not represent connection flexibility, temperature, relief valves, air entrainment or actual high-rate device response. A fit is not authorization to use it in building NLTHA. No actual experimental CSV is supplied in the repository, so no experimental calibration is asserted or computed in this commit.

References: [ViscousDamper material](https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material), [twoNodeLink](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/TwoNodeLink.html). FVD RC context: Korkmaz & Kircil (2026), DOI 10.3390/buildings16040711.

## Separate-test comparison (optional)

Use a second measured CSV and a physically independent test identity. Example (replace all example paths, IDs and bounds with reviewed values):

    python 09_CALIBRATE_FVD_FROM_TEST.py train.csv --output Local_FVD_Comparison --validation-csv independent.csv --training-test-id A --validation-test-id B --validation-citation "reviewed test report and measurement convention" --validation-sign 1 --validation-initial-force-kn 0 --maximum-nrmse 0.05 --maximum-peak-error 0.10 --maximum-work-error 0.10

The example limits are illustrations only; they are not project or code requirements. The sign and initial force must be determined independently of model agreement. The new report stores a separate input fingerprint and fixed-parameter prediction. A comparison within declared bounds does not grant experimental or building acceptance. No raw data are supplied or uploaded by this command.

## 2026-12-04 — scoped calibration integrity review

Chalarca, Filiatrault and Perrone (2022), L004, Structures 43, 388–406, Eq. 2, [DOI](https://doi.org/10.1016/j.istruc.2022.06.051), and [OpenSees ViscousDamper documentation](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html) confirm the gap-free Maxwell series equation. Units K kN/m, Cd kN*(s/m)^alpha; converting a coefficient in kN/(mm/s)^alpha to kN/(m/s)^alpha multiplies by 1000^alpha, not 1000 for nonlinear alpha. Fit parameters are candidates, not literature values or certified device properties. Exact parsed CSV byte fingerprints now identify the actual training and independent snapshots; duplicate/ambiguous headers, short or extra rows, malformed histories, nonfinite state and residuals are refused. The internal-force comparison column is appended without renaming legacy raw-force columns. CSV and JSON use shared atomic writers (individual files, not a transactional bundle); use a fresh local output folder to avoid stale evidence from earlier runs. Local Jacobian rank/singular values and proximity to numerical bounds are diagnostic only; rank is not proof of parameter identifiability. The fit still uses 40 samples minimum, same optimizer bounds and tolerances, same training split/sign selection and same Radau recurrence. Precomputed inverse exponent and training slices avoid small redundant operations; no runtime speedup measured. The linear analytical witness and snapshot/sign regression are synthetic software tests only, not test-calibrated parameters. No native device or building acceptance is granted. Existing Module 29 native benchmark and independent-history comparator remain unchanged.

## Resolving measured velocity pulses

The solver caps Radau's internal time step at the shortest observed sampling interval in the current block. It starts a new block when adding an interval would make the longest interval more than four times the shortest. This limits the work imposed by an isolated short interval on an irregular clock. At each boundary the next block starts with the force computed at the shared sample. Velocity is interpolated linearly between measurements, and forces are returned at the supplied times. The Maxwell equation and Radau tolerances are as documented above.

An analytical linear-Maxwell regression exercises a triangular velocity pulse on uniform and irregular sample clocks. Both traces previously returned zero force. The analytical forces at the ends of the two pulses are 0.951428 and 1.218617 kN, respectively. Tests also check their subsequent force decay, including across the irregular clock's short interval. Laboratory calibration, an independent measured cycle and native device qualification still require their own evidence.

The step limit increases the cost of a solve. In a local Python 3.12 comparison against `6391a924`, the median of seven single solves on a 1,001-sample synthetic sinusoidal velocity history with alpha = 0.3 increased from 0.157 to 0.523 CPU seconds on a uniform clock and from 0.175 to 0.813 CPU seconds on a jittered clock. On the jittered history the maximum difference from a tighter physical-time Radau reference was 0.000033 kN.

On 1,001-point synthetic nonlinear sinusoidal traces, the median solve time over seven runs rose from 0.157 to 0.523 s on a uniform clock and from 0.175 to 0.813 s on a jittered clock. The maximum force difference from a tighter physical-time reference was 0.000033 kN. These are direct ODE solve measurements, and total fit time depends on the data and optimizer.


## 2026-12-05 — Module 09 calibration integrity

Prepare immutable chronological velocity/time blocks once per training history; reuse across both sign routes with fresh force states and unchanged signed Maxwell equation, Radau tolerances, measured step cap and grouping. Reuse SVD singular values for rank with NumPy's default tolerance. Store sign attempt diagnostics and separate full-replay training RMSE. Compare, fingerprint and parse the same byte snapshots, validate independent bounds before fitting, and require a fresh empty exclusively reserved output directory. A failed run may retain partial output and the reservation; use a fresh folder to retry. Individual files remain atomic, not a transactional bundle; concurrent external directory replacement is not fully excluded. The Git-pinned synthetic irregular-clock benchmark requires exact force arrays for three parameter sets. It measures repeated direct ODE solves after preparation, not device testing or full fit timing. No actual measured device CSV was identified in inspected tracked calibration assets. No adopted parameter, equation, bounds, or experimental/building approval changed.


### Integrated Module 01 route

The Material laboratory tab opens the existing Module 09 CLI with an explicitly selected actual measured CSV and a fresh output below the selected export's `09_SOFTWARE_DIAGNOSTICS/RUNS/MATERIAL_LAB/calibrate_fvd_from_test/`. The CLI still accepts custom output paths and independent validation options. No experimental data or independent-test thresholds are invented. The GUI shortcut is fit-only; use the CLI for optional independent comparison.
