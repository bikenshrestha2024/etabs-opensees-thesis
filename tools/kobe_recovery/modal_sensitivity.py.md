# M6 inverted V under the full 40.94 s Kobe input

This [reduced sensitivity study](modal_sensitivity.py) isolates integration step and coefficient effects. It uses a gravity-loaded, **elastic 96-mode structure** with 40 nonlinear Maxwell dampers. The 100 opening forces come from a [linear projection](layout_basis.py) using the [elastic hinge stiffness](../../components/model/lintel_beam_hinge.py) of 10⁸ kN/m times relative vertical movement (j minus i), including initial gravity slip. This calculation cannot reproduce nonlinear cracking, slipping, material stress jumps, nodal imbalance or the physical capacity of an apex. Use the [local nonlinear evidence](refined_inverted.py.md) and the [joint screen](apex_capacity.py.md) separately. A rapid modal solve gives no reliable duration estimate for nonlinear tower analysis.

## Reproduce and audit

Run from One_Metre with the checkout on PYTHONPATH. Use the project Python environment and sequential MKL. The default report is `Joint_Review/Consistency/NodePhases/Sensitivity.html`. Existing outputs are protected. For a repeat, give a fresh name such as `--name Sensitivity_repeat`.

```powershell
$env:MKL_THREADING_LAYER = 'SEQUENTIAL'
$env:OMP_NUM_THREADS = '1'
python -B -m tools.kobe_recovery.modal_sensitivity
```

The reader checks the active [M6 selection](inverted_design.py.md), modal receipt, retained effective mass, Kobe component hashes, basis, kernel and engine. It uses the inverted V projections in the established [comparison basis](chevron_screen.py.md). The 1.25 ms reproduction must match the six saved coefficient and orientation envelopes for roof, base, drift and maximum device force. Nominal signed histories must also match the stored data. The reproduction tolerances are numerical consistency checks only.

* `Report.json` gives input and output hashes and the ordered labels for the 194 channels. Each of 18 NPZ archives holds 4,095 synchronized 10 ms observations of roof displacement, projected base shear, 25 signed centre drift ratios per direction, 40 signed axial device forces and 100 linearly projected opening shears. The internal absolute force peaks are also included.
* `Peaks.csv` records the response envelopes, maximum energy error relative to peak input work and elapsed solve times. Force envelopes include all internal steps. Other response peaks are sampled at record times.
* `Differences.csv` contains 3,104 comparisons, one row per channel per contrast. Signed difference means target minus reference at the time of maximum absolute difference. Relative difference divides its magnitude by the absolute peak of the reference channel and is blank for a zero denominator. The higher-drift subset requires the storey 13 centre vector drift to reach 0.30% in both solutions at the same sample. This threshold matches the local study and has no code acceptance meaning.
* [Tests](../../tests/test_modal_sensitivity.py) cover reversals, missing data, reference matching and paired higher drift samples. Set `M6_MODAL_HOME` to One_Metre to verify the private outputs too.

## Results

Both assignments ran from rest to 40.94 s. The two horizontal components acted together. Retained effective mass was 94.34% in X and 93.15% in Y. All three active layouts use the same nominal coefficient of 5,200 kN·(s/m)^0.4 per leg, with 4,420 and 5,980 as property trials. The ground motions, 2.5% modal damping, 362,478.46 kN/m spring stiffness and 0.4 exponent were unchanged. The project chose the coefficient multipliers. They do not represent verified manufacturer limits.

| Nominal C at 0.625 ms | Roof X / Y mm | Centre drift X / Y % | Base X / Y kN | Max device kN |
|---|---:|---:|---:|---:|
| XY | 456.87 / 649.72 | 0.5969 / 0.8746 | 91,645 / 65,213 | 2041.99 |
| YX | 430.60 / 626.19 | 0.5689 / 0.8114 | 93,794 / 58,365 | 1941.61 |

The next table reports absolute changes across both orientations. Each column is searched independently. The last column compares each leg's internal absolute peak between solutions. The other columns compare synchronized samples, including the signed device and opening forces.

| Comparison | Roof mm | Drift percentage points | Base kN | Device kN | Opening 462 kN | Opening 710 kN | Device peak kN |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2.5 to 1.25 ms | 2.6373e-05 | 2.7627e-07 | 0.13501 | 0.005014 | 0.0065921 | 0.006272 | 0.114 |
| 1.25 to 0.625 ms | 1.6407e-06 | 1.7173e-08 | 0.0084409 | 0.0003238 | 0.00040941 | 0.00039004 | 0.021977 |
| ±15% C at 0.625 ms | 35.698 | 0.046387 | 3296.5 | 294.27 | 32.412 | 29.2 | 291.6 |

The last step reduction changed projected shears by up to 0.00035824 kN at 462 and 0.00035648 kN at 710 during matched higher drift. Of all openings, 473 had the greatest full-history refinement difference, 0.00081728 kN. Changing the coefficient had much larger effects within this model. The 18 solver calls took 19.65 s in this measurement, excluding basis construction, validation and recording.

## References and limits

* Applied Technology Council for NIST (2017), [*Guidelines for Nonlinear Structural Analysis for Design of Buildings, Part I – General*, NIST GCR 17-917-46v1, §5.2.2.2, PDF p. 88](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=88), [DOI 10.6028/NIST.GCR.17-917-46v1](https://doi.org/10.6028/NIST.GCR.17-917-46v1). The comparison adopts the step-halving principle. The NIST passage discusses implicit analysis. The separate [screening kernel](layout_kernel.py.md) uses explicit RK4 with a work-balance check and requires independent numerical assessment.
* [OpenSeesPy, ViscousDamper Material, §4.14.5.4](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) documents the series spring and nonlinear dashpot and identifies K, Cd and alpha. This calculation integrates a modal state equation directly. Validate the actual OpenSees FVD histories, opening equilibrium and mesh before interpreting nonlinear building response.
