# Independent force replay for the common inverted V layout

The [suite checker](suite_devices.py) exercises all 80 assigned legs across M2, M4 and M6. Each of eight paired motions runs twice, in XY and YX, from rest. The 48 reduced analyses give 1,280 individual checks at the common nominal properties. These calculations use 96 elastic structural modes coupled to nonlinear Maxwell dampers. The underlying motions and member deformations are shared with the model under test. This provides a second calculation of damper force, with no independent evidence of nonlinear wall response, anchorage capacity or physical device suitability.

## Method and evidence

1. Check the [common schedule](inverted_design.py.md), basis, motion hashes, numerical kernel, source steps and case identities. Use the [registered motions](suite_inputs.py), checked acceleration conversion and simultaneous components to their last common sample. One extra Loma Prieta B sample remains in the source. There is no appended ring-down, scaling change or chaining of earthquakes.
2. Recompute the [coupled modal solution](layout_screen.py.md) with a 1.25 ms internal step. The projected link extension and velocity are the modal coordinates and rates multiplied by each leg's inverted V axial projection. Every internal peak force, piston stroke, piston speed and dashpot work must match the corresponding [saved device record](inverted_demands.py.md) to relative and absolute tolerances of 10⁻⁸ in the recorded units. This is a data reproduction check.
3. From zero force, integrate each leg's force rate separately by RK4 at 1.25 and 0.625 ms. The replay never inputs the coupled force. With force in kN, axial velocity in m/s and stiffness in kN/m, the rate is `K [v − sign(F) (|F| / C)^(1/α)]`. The exponent is 0.4, K is 362,478.461 kN/m and C is 5,200 kN·(s/m)^0.4. These are the project model inputs. A link can shorten under positive tension during spring unloading.
4. Source clocks are 5, 10 or 20 ms. For local time fraction r between two samples, start from linear velocity interpolation and add `6 r (1−r) [Δu/Δt − (v₀+v₁)/2]`. This is the derivative of the cubic Hermite displacement fit. It reproduces both recorded endpoint velocities and the net displacement increment. Replay with linear velocity alone as an interpolation sensitivity check. The finer substeps integrate the fitted motion and cannot reconstruct missing reversals.
5. Compare signed forces at identical recorded times. The primary error is the maximum absolute difference between the fine cubic replay and coupled history. Relative error uses each device's absolute internal peak. The reversal metric uses the ends of intervals with opposite nonzero sampled velocity signs. It misses exact-zero crossings at sample points and reversals entirely between samples. The sampled peak gap compares internal and recorded absolute maxima of the coupled history. Neither diagnostic sets a design tolerance.

## Results

Every reference envelope matched. The 48 coupled and independent runs took 84.55 s in one sequential process, including input validation and first-call compilation, excluding initial basis generation. Each table entry is the maximum of its own quantity and can involve a different motion or device.

| Layout | Checks | Cubic replay error kN | Relative error % | Linear velocity error kN | Replay refinement kN | Reversal error kN | Internal peak missed by sampling kN |
|---|---:|---:|---:|---:|---:|---:|---:|
| M2 | 320 | 0.03770 | 0.001997 | 14.37 | 9.607e−6 | 0.02510 | 5.015 |
| M4 | 320 | 0.03306 | 0.001923 | 11.91 | 8.046e−6 | 0.02455 | 4.038 |
| M6 | 640 | 0.09445 | 0.004964 | 22.91 | 1.330e−5 | 0.08144 | 17.479 |

The largest simultaneous discrepancy occurred at 4.64 s in Northridge YX on M6 device 104963. The coupled solver reported −1,459.8127 kN and the cubic replay gave −1,459.9071 kN. Northridge has the coarsest 20 ms grid. The largest difference using linear velocity alone occurred on device 104972 under the same assignment. Integrating linear velocity missed the projected displacement by up to 0.05478 mm. Changing interpolation had a larger effect than halving the replay step.

For sizing, keep the substep envelopes. Northridge XY on M6 device 104973 missed 17.479 kN when considering only the recorded samples. This numerical check covers nominal C. Use the assigned property variations and separate sizing reserve for the design study. Check real maximum device properties and load transfer before making a capacity decision.

## Run and inspect

Use the research environment from the private One_Metre directory with the checkout on PYTHONPATH. This runs one numerical process. For a repeat, specify a fresh `--name Device_check_repeat` to retain earlier results.

```powershell
$env:MKL_THREADING_LAYER = 'SEQUENTIAL'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:NUMBA_NUM_THREADS = '1'
python -B -m tools.kobe_recovery.suite_devices
```

The output folder is `Joint_Review/Consistency/NodePhases`. Open `Device_check.html` for the 48 cases. The CSV contains one summary per leg and assignment, including the time and both signed forces at maximum difference. The JSON records inputs, source fingerprints, elapsed time and the CSV digest. The [tests](../../tests/test_suite_devices.py) include a scalar force-rate comparison, a reversal and a net movement check. For private output validation set `M6_MODAL_HOME` to One_Metre.

## References

* Bryan Chalarca, Andre Filiatrault and Daniele Perrone (2022), [*Parametric study and prediction models of the seismic response of single-degree-of-freedom structural systems equipped with Maxwell material fluid viscous dampers*](https://doi.org/10.1016/j.istruc.2022.06.051), *Structures* 43, pp. 388–406, Eq. 2 and Fig. 2. The replay uses the constitutive relation and series stiffness concept, with project properties in kN, m and s.
* [OpenSeesPy, ViscousDamper Material, §4.14.5.4](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) defines the Maxwell spring and nonlinear dashpot. This replay uses an independently coded ordinary differential equation. See [native local force replay](force_replay.py.md) for the separate component test.
* Applied Technology Council for NIST (2017), [*Guidelines for Nonlinear Structural Analysis for Design of Buildings, Part I – General*, NIST GCR 17-917-46v1, §5.2.2.2, PDF p. 88](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=88), [DOI 10.6028/NIST.GCR.17-917-46v1](https://doi.org/10.6028/NIST.GCR.17-917-46v1). The replay borrows the step-halving principle. Actual structural integration requires its own verification, as in the [Kobe sensitivity study](modal_sensitivity.py.md).
