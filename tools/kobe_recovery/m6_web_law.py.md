# M6 unconfined wall concrete

**The reconstructed web and cover matrix reaches 99.278 MPa under uniaxial compression.** That exceeds its PEER specimen peak by 77.99%. This affects the concrete used in the original models as well as any trial that keeps the same web and cover layers. It does not quantify the resulting change in structural resistance.

## Input trace

The XY_02, YX and Load_Path/SharedPair/XY receipts have identical model, layered transfer and confined assignment hashes. Each builder matches its own saved digest. Both builders call the same [wall section factory](../../components/nonlinear_time_history/core_wall_history.py#L132-L152). It takes the [PEER specimen card](../../components/nonlinear_time_history/material_source_sets.py#L58-L70) from the [material register](../../components/sections/verified_source_values.py#L6548-L6555). See [PEER 2015/12, Appendix B.3, printed pp. 90–91](https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf#page=103) for specimen RW-A15-P10-S78.

The script captures the actual command issued by the archived factory in a separate process and checks the layer tags. Material 310000011 is wrapped by plate material 310000012. All three concrete layers in each of the 1,250 regular panels use that wrapper. The same wrapper supplies the two outer layers of each of the 3,000 confined panels. Their middle layer has a distinct material. The test traces saved files and factory calls. It does not inspect live process memory.

The [OpenSees command](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html) takes E, ν, ft and fc, followed by optional β, Ap, An and Bn. The factory sends 37,253.871 MPa, 0.2, 2.315246 MPa and 55.778587 MPa, converting stresses and modulus to kPa. It supplies neither peak strain. The four omitted parameters default to 0.6, 0.5, 2.0 and 0.75. Supplying these explicitly gave identical X-direction compression and tension curves. In the [native compression law](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L459-L512), hardening beyond the initial threshold explains the [peak multiplier](m6_wall_law_trial.py.md).

## Free-lateral native tests

The [script](m6_web_law.py) uses the [single-quad compression test](m6_wall_law_trial.py) with independent transverse displacements. The tension variant pulls the same face outward and reverses signed readings for the same equilibrium checks. Both axes were checked with 1,000 and 2,000 increments per reference strain. The original compression test extends to 7.5 times the PEER strain to capture the peak. The other tests extend to 2.5 times the reference strain. Values below are positive magnitudes at the finer common resolution in OpenSees 3.8.0.

| Matrix and loading | PEER peak MPa | PEER strain | Measured peak MPa | Measured peak strain | Stress at PEER strain MPa |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original compression | 55.778587 | 0.002371 | 99.277682 | 0.01223317 | 64.697500 |
| Fitted compression | 55.778587 | 0.002371 | 55.778586 | 0.002371 | 55.778586 |
| Both in tension | 2.315246 | 0.000080 | 2.315018 | 0.00006216 | 2.005491 |

The original compression stress at the specified strain is 15.99% high. The tensile peak occurs 22.3% early, and tensile stress at the PEER strain is 13.38% low.

## Compression-only candidate

The trial retains E, ν, ft, Ap and An. With Bn = 1.2 it uses the [normalized peak](m6_wall_law_calibration.py) to obtain fc = 52,319.862151 kPa and β = 0.284454718. This is one numerical choice. A preliminary β = 0.6 fit had a small extra stress drop near damage onset and was discarded. The selected candidate had one maximum, positive stresses and monotone post-peak softening at 500, 1,000, 2,000 and 4,000 increments to peak on both axes.

This fit addresses only the compression peak and strain. The tensile strain discrepancy remains. The tests omit cyclic unloading, confinement, biaxial states, crack transfer and shell bending. Post-peak energy, specimen equivalence and building response remain unverified.

Run from the repository root in a fresh Python 3.12 process using the existing host installation.

```text
python -B -m tools.kobe_recovery.m6_web_law "<M6_Edge_Kobe>"
python -B -m unittest discover -s tests -p test_m6_web_law.py -v
```

The script protects existing `Load_Path/Law/Web.json` and `WebFit.json` receipts. Their `args` arrays are the four original and eight candidate constructor values, respectively. [Tests](../../tests/test_m6_web_law.py) cover response signs, retained inputs and infeasible target strains.
