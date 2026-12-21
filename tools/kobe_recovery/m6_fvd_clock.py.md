# Native Maxwell replay through 2.80 s

The original clock reproduced all 40 recorded forces to within 8 × 10⁻¹³ kN. At 20 ms, link 104954 differed by 9.799 kN at 2.54 s. That equals 1.845% of its reference peak over the matching times.

## Scope

The source is `Load_Path/SharedPair/XY` under the private M6 study. The [script](m6_fvd_clock.py) checks the shared-node XY assignment, the model identity and the order and source frame of each link. It uses 316 samples per link from zero through 2.80 s, including accepted subdivisions. The receipt fingerprints the CSV prefix, assembly and assignment. No solver input or building response is edited.

Each isolated axial twoNodeLink uses the project [ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) definition, K = 362,478.461 kN/m, Cd = 5,471 kN/(m/s)^0.4, exponent 0.4 and zero gap. The original material integration defaults are retained. A [Plain ground motion](https://openseespydoc.readthedocs.io/en/latest/src/groundMotion.html) prescribes both relative displacement and relative velocity as separate [Path series](https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html) with all original knots. The imposed massless ends need no inertia input. An independent unforced oscillator supplies a free equation. Newmark uses γ = 0.5 and β = 0.25 with Newton and NormDispIncr at 10⁻⁸.

The comparison checks the prescribed values against linear interpolation. It compares native signed basicForce values at times common to both clocks, rounded to 11 decimals. There is no force interpolation. The percentage history error is the maximum absolute signed-force difference per link divided by that link’s common-time reference peak, then maximized over all links.

## Results with OpenSees 3.8.0

| Step | Steps | Shared times | Max ΔF magnitude, kN | Max history error | Max link work error | Total work change |
|---|---:|---:|---:|---:|---:|---:|
| Accepted | 315 | 316 | 7.96 × 10⁻¹³ | <10⁻¹²% | <10⁻¹²% | 0% |
| 5 ms | 560 | 307 | 0.26964 | 0.03675% | 0.02029% | −0.00126% |
| 10 ms | 280 | 281 | 2.46233 | 0.35626% | 0.30605% | −0.00555% |
| 20 ms | 140 | 141 | 9.79904 | 1.84539% | 0.48534% | −0.13138% |

Work follows [the project recorder](../../components/nonlinear_time_history/device_recording.py). Trapezoids integrate signed terminal force times velocity. This includes changes in stored spring energy. The table uses the identical common times for both integrals in each comparison. The full reference work is 52.07222 kJ. Integrating each trial on its own grid gives 52.03216, 52.05893 and 52.05321 kJ respectively.

Using each grid’s own peaks, the maximum absolute per-link peak difference relative to the recorded peak is 0.236%, 0.635% and 2.162% respectively. The largest force magnitude across the devices falls from 996.604 kN on the accepted clock to 980.617 kN at 20 ms. Coarse steps can pass over knots, and interpolated velocity can differ from the derivative of linearly interpolated displacement. A fixed step result therefore includes sampling differences. No building feedback, wall response, time-step acceptance, convergence tolerance or full-record adequacy can be inferred from this imposed-motion test.

## Reproduce

Use the project Python 3.12 environment from the repository root. Set `M6_OPENING_ROOT` to the private `M6_Edge_Kobe` directory. Each invocation starts a fresh process. Existing files in `Load_Path/Step_Trials/FVD` are protected. To repeat the study, point the command at a fresh study directory containing the same three source files under `Load_Path/SharedPair/XY`.

```powershell
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
foreach ($clock in 'accepted','5','10','20') {
    python -B tools/kobe_recovery/m6_fvd_clock.py $env:M6_OPENING_ROOT $clock
    if ($LASTEXITCODE) { break }
}
python -B -m pytest -p no:cacheprovider -q tests/test_m6_fvd_clock.py
```

The four CSVs contain per-link comparisons. Each JSON contains the aggregate measures, source digests, prescribed-path errors and CSV digest. The tests verify the work sign, common times and, when the private study is available, the saved receipts.

## Numerical method in the Studio damper editor

OpenSees identifies the material integrator with `NM`. Method 1 is
Dormand–Prince 5(4). Method 2 is sixth-order Adams–Bashforth–Moulton.
Method 3 is the modified Rosenbrock triple. The native M6 worker uses
OpenSees defaults. Both reviewed M6 Studio project files contain 40 device
definitions with method 1 selected. The internal settings for these runs
were zero gap, relative tolerance 10⁻⁶, absolute tolerance 10⁻¹⁰ and a
maximum of 15 internal halvings. The building's Newmark integrator and
adaptive step recovery are configured separately.
[OpenSees ViscousDamper parameters](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html)

The later inverted V benchmark kept the 40 common devices and the recorded
accepted time grid in each replay. It includes the XY and YX arm controls
through 3.50 s and the released-arm XY prefix through 2.60 s. The
independent reference integrated the Maxwell force equation with classical
RK4 and linearly interpolated axial velocity. Splitting each accepted step
into 16 and 32 RK4 increments changed the reference by at most
4.15 × 10⁻⁸ kN. A second comparison checked that method 1 reproduced the
recorded native forces.

| Method | Largest force error against refined RK4 | Range of per-history median replay times |
|---|---:|---:|
| 1 · Dormand–Prince 5(4) | 0.000022 kN | 0.032–0.057 s |
| 2 · Adams–Bashforth–Moulton | 0.6341 kN | 0.034–0.060 s |
| 3 · Modified Rosenbrock triple | 0.2588 kN | 0.438–0.488 s |

Retain method 1 for the current Kobe comparison. It had the smallest
constitutive integration error and the shortest median replay in all three
histories. Three timed replays per method and history include assembly and
reading the device output. These timings describe the isolated devices.
The replay holds building motion fixed and gives no measure of
tower runtime or wall-junction convergence. Per-device results and source
fingerprints are retained in the private study's
`FVD_Integration_Method_Accuracy.json`.

Sarven Akcelyan, Dimitrios G. Lignos and Tsuyoshi Hikino (2018),
“Adaptive numerical method algorithms for nonlinear viscous and bilinear
oil damper models subjected to dynamic loading,” *Soil Dynamics and
Earthquake Engineering*, 113, pp. 488–502, report component and shake-table
validation of the material integration approach. [DOI 10.1016/j.soildyn.2018.06.021](https://doi.org/10.1016/j.soildyn.2018.06.021)
