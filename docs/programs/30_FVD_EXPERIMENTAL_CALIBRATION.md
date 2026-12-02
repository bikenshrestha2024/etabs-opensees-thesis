# 30 — Fluid viscous damper experimental calibration

This is a **measured-data fitting pipeline**. It is intentionally disabled when no laboratory/manufacturer time-history data are available. The existing material catalog includes example K/Cd/alpha inputs, not device-specific experimental force loops.

Prepare a CSV with exact columns time_s, displacement_m, force_kN and optionally velocity_m_s. Minimum 40 chronological observations, finite values, time starting at zero, units kN–m–s. It is better to include multiple displacement amplitudes and frequencies and independent test cycles.

Run from Spyder-compatible repository root:

    python 30_CALIBRATE_FVD_FROM_TEST.py "D:/Thesis/FVD_Test/measured.csv" --output "D:/Thesis/FVD_Test/Calibrated"

The launcher checks both output paths before fitting. It rejects `FVD_Measured_vs_Maxwell.csv` or `FVD_Calibration_Report.json` if either path identifies the measured input file.

The script solves the Maxwell equation dF/dt=K*(v-sign(F)*(|F|/Cd)^(1/alpha)) with SciPy's Radau integrator and fits K, Cd and alpha by least squares. The training interval must contain measurable displacement and force variation. When velocities are inferred, the training derivatives use only training samples. The script selects the converged load-cell sign using training RMSE and then reports the error on the remaining samples.

**Limitations:** The split is time-based within ONE test, not independent experimental validation. K/Cd/alpha are often non-identifiable from one frequency/amplitude; compare independent load cycles and mechanical capacities. The model fitted to actual displacement and total force may not represent connection flexibility, temperature, relief valves, air entrainment or actual high-rate device response. A fit is not authorization to use it in building NLTHA. No actual experimental CSV is supplied in the repository, so no experimental calibration is asserted or computed in this commit.

References: [ViscousDamper material](https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material), [twoNodeLink](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/TwoNodeLink.html). FVD RC context: Korkmaz & Kircil (2026), DOI 10.3390/buildings16040711.

## Separate-test comparison (optional)

Use a second measured CSV and a physically independent test identity. Example (replace all example paths, IDs and bounds with reviewed values):

    python 30_CALIBRATE_FVD_FROM_TEST.py train.csv --output Local_FVD_Comparison --validation-csv independent.csv --training-test-id A --validation-test-id B --validation-citation "reviewed test report and measurement convention" --validation-sign 1 --validation-initial-force-kn 0 --maximum-nrmse 0.05 --maximum-peak-error 0.10 --maximum-work-error 0.10

The example limits are illustrations only; they are not project or code requirements. The sign and initial force must be determined independently of model agreement. The new report stores a separate input fingerprint and fixed-parameter prediction. A comparison within declared bounds does not grant experimental or building acceptance. No raw data are supplied or uploaded by this command.
