# Member4000 · short Northridge diagnostics

These are startup tests of the direct OpenSees model. They do not rate the dampers, establish strong-motion response, prove local force transfer or release the full suite. The first fraction of a second cannot establish which member will govern.

## Verified M2 startup

The strict confined RC run accepted all 48 steps to 0.120 s with 48 attempts, at most two iterations and no tolerance relaxation. Total runtime was 326.45 s including preparation and gravity. The preloaded first modal period was 2.40123 s. The 80-mode extraction first crossed 90% effective mass in X at mode 8 and in Y at mode 65. These describe the nonlinear assembly at the start of the record.

| Quantity | X | Y |
| --- | ---: | ---: |
| Signed peak base shear, kN | +87.565 | −1,390.430 |
| Signed peak roof movement, mm | +0.02112 | −0.73355 |
| Maximum interstorey drift ratio | 0.000001856 | 0.00002568 |
| Maximum difference from the summed 32-support recorder, kN | 2.60 × 10⁻⁷ | 2.08 × 10⁻⁶ |
| Maximum cut discrepancy after including base mesh and imposed-motion terms, kN | 4.88 × 10⁻⁹ | 4.41 × 10⁻⁷ |

The maximum absolute X and Y shear differences between strict and relaxed RC histories through 0.020 s were 0.000496 and 0.00636 kN. Over 0.120 s the corresponding differences between strict RC and the elastic tower were 3.257 and 104.283 kN. The largest recorded signed device force in the strict RC run was +2.676 kN at 0.100 s on tag 710009. The 20-device link work was 1.9000 × 10⁻⁵ kJ, almost entirely stored in the series springs. Piston work was only 3.26 × 10⁻⁹ kJ.

The project energy check divides maximum absolute residual by peak absolute input over the full interval considered. The strict run gave 0.00050363 / 2.62868 kJ, or 0.01916%. At the common 0.020 s endpoint both RC runs gave 1.51666%. At 0.0025 s the strict residual was 6.20 × 10⁻⁶ kJ against only 1.24 × 10⁻⁵ kJ input, about 49.9% on the running denominator. The lower final fraction reflects increased excitation and must not be attributed to tightening the solver tolerance.

## Scope and data

- Building height 100 m over 25 storeys. The geometry, loading and mass come from the hash-checked Member4000 assemblies. Explicit coupling beams replace the opening headers. The analysis uses 32 physical supports, seismic preload D + 0.3L with zero accessible roof live load in this combination, and P–Delta transformations. The ordinary full gravity case retains the roof live load. No connection hardware mass is included.
- The matched 1994 Northridge pair uses RSN1086 Sylmar 090 along X and 360 along Y together. The two 1,999-sample, 0.020 s records cover 39.96 s. OpenSees applies their values in g with a factor of 9.81, once, without any new spectral scaling. Both sources are checked against the local soil-C record register. Keep the waveforms and their derived samples private.
- M0 has no dampers or braces. M2 replaces 20 host members with one nonlinear ViscousDamper each at storey 13 before applying gravity. The model keeps the assigned host weight in the nodal ledger. The proposed coefficient is 5,200 kN·(s/m)^0.4, exponent 0.4 and series stiffness 362,478.461 kN/m. These are input parameters. The study has no qualifying response grid for this geometry and no manufacturer test history.
- The initial 0.120 s comparisons use an elastic tower, with only the M2 devices nonlinear, 48 increments of 0.0025 s and 2.5% Rayleigh targets. The five dynamic CSV streams are checked for finite data and correct clocks. The binary member histories are sampled every 0.020 s. The elastic domain cannot return nonlinear RC panel or fibre histories. The unavailable channels are listed in each full recorder index.
- The two additional M2 tests use confined RC sections, 100 coupling-beam shear hinges, nonlinear wall panels, explicit P36 plate shells and the same device proposal. Both start from time zero. The first requests 0.020 s at a relaxed NormDispIncr tolerance of 10⁻⁵. The next requests 0.120 s at the project's strict 10⁻⁷ tolerance. Neither test changes the tolerance during a run.
- The elastic wall-edge plan splits 200 additional panels, with 1,100 wall-to-slab and 100 corner compatibility links. The nonlinear assembly uses the 3,200 original wall panels and 3,200 matching steel shells. Equivalent local transfer between discretizations remains unverified. An idealized common-node plate does not demonstrate bond, anchorage or local buckling performance.

## Where to look

1. `Summary.csv` lists signed extrema from the two elastic-tower tests. A negative entry retains the sign of the greatest magnitude. Each referenced run folder holds `Signed.json`, `Evidence.json` and the original recorder files. A failed process without verified results contributes no response to the summary.
2. Base shear is the negative change in support reaction from frozen gravity. The first-storey member cut includes the other base mesh nodes. The elastic tests retain the difference and independently verify the sum over the 32 physical supports. The RC test also captures the mesh and imposed-motion terms in `BaseCheck.csv`.
3. Link displacement comprises spring extension and piston stroke. [OpenSees ViscousDamper documentation](https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material) Subtract the force increment divided by the individual series stiffness to recover piston stroke. The elastic M2 recorder integrates signed trapezoidal force against the piston increment. Stored elastic energy plus piston work reproduces total work of all links. Small differences of nearly equal displacements are sensitive to numerical precision. Use these tiny startup values for recorder checks only.
4. Each `RCM2_*` folder contains one independent nonlinear test. Check `Evidence.json`, the signed readback in `Signed.json`, `NONLINEAR_RC/Exploratory_Summary.json`, `NONLINEAR_RC/XY/Full_Recorder_Index.json` and `NONLINEAR_RC/isolated_model/Designed_Reinforcement_In_Model.json`. The 20 frame IDs 103751 through 103770 absent in the frame-only final output are the 20 host members replaced by FVDs 710001 through 710020. Check the latter in `FVD.csv`. Native DKGQ transverse shear is unavailable. The recorder uses simultaneous nodal actions for cuts. Missing or incomplete output carries no pass credit.
5. `M2_Comparison.csv` compares the same time, direction and channel on every common increment. The relative difference is the largest absolute pointwise difference divided by the largest absolute strict value in that group. It is sensitive to tiny response amplitudes. The first comparison changes only convergence tolerance over the common eight increments. The second compares two model representations over 48 increments. It cannot isolate material nonlinearity from changes in mesh, damping or other modeling assumptions.

## Reproduction from the repository root

Use the project OpenSeesPy environment. Keep the Python modules here beside the input case folders, design schedules and privately supplied records. Each solve creates an isolated results folder. Run one at a time.

```powershell
$sm = '../outputs/Member4000/Smoke'
$py = 'python'
& $py -B -u "$sm/startup.py" M2 --run
& $py -B -u "$sm/startup.py" M0 --run
& $py -B "$sm/signed.py"
& $py -B -u "$sm/nonlinear.py" M2 --demand
& $py -B -u "$sm/nonlinear.py" M2 --check
& $py -B -u "$sm/nonlinear.py" M2 --run
& $py -B -u "$sm/nonlinear.py" M2 --strict
```

The strict analysis compares its input identities against the archived `RCM2_1798366841543332000/Evidence.json`. Changes stop the run. To recheck the existing results without starting an analysis, use

```powershell
& $py -B "$sm/compare_rc.py" "$sm/M2_XY_1798365954950026400" "$sm/RCM2_1798366841543332000" "$sm/RCM2_1798367134269620000"
```

The single-process section adapter reads all seven current model hashes and the direct common cage schedule. Beam fibre counts, offsets and effective depths follow each assigned layer. Bars within each layer use symmetric spacing for section integration. Column fibres follow the common coordinate file and include the supplied diameters. The hinge adapter uses each selected diagonal group's actual angle, area and Fe550 grade, checking its nominal strength against 2 As fy sin θ. It preserves the project hinge backbone, with a separate demand file generated on the current M2 geometry. The ALL_ENDS setting confines 120 extra wall ends beyond the required end-zone schedule. The project axial stiffness sensitivity factor for RC beams is 10⁻⁵. These assumptions require review before any full history.

## Implementation references

- `components/nonlinear_time_history/damped_outrigger.py`, `building_exploratory.py`, `designed_reinforcement.py` and `energy_balance.py` define the transient analysis, section and recorder conventions.
- The source modules identify NBC 105:2025 §5.2 and Table 5-1 for the preload basis, Annex A §5.5.2 for the diagonal beam steel calculation and PEER 2015/12 Appendix B.3 for the nominal material curve shapes.
- The confinement implementation follows Mander, Priestley and Park (1988), [Theoretical Stress-Strain Model for Confined Concrete](https://doi.org/10.1061/%28ASCE%290733-9445%281988%29114%3A8%281804%29). For the basis of the axial flexibility sensitivity, see [Barbagallo et al., On the fibre modelling of beams in RC framed buildings with rigid diaphragm](https://doi.org/10.1007/s10518-019-00723-z). These references describe modeling choices. No project qualification follows from a citation.
