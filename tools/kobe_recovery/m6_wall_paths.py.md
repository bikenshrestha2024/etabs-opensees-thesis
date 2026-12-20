# M6 web and confined matrix checks

The [wall input audit](m6_wall_audit.py.md) traced a mismatch between the M6 research assignment and the materials in the original shell assembly. The [new coupon test](m6_wall_paths.py) checks the fitted commands independently of the tower response. It uses the same single checked-in [section builder](m6_wall_trial.py) as the local joint tests.

## Why the original matrix reached 99.28 MPa

The project assignment in `Research_Material_Assignment_V161.json` uses the overrides `wall.fpcc_mpa = −45`, `wall.epcc = −0.002683` and `wall.Ec_mpa = 33541.02`. These are research inputs. The ETABS shell property name is M45. That label alone cannot establish cylinder strength or a tested stress–strain relation.

1. The historical [replacement factory](../../components/nonlinear_time_history/core_wall_history.py) took its unconfined card from a different source. K. Kolozvari, K. Orakcal and J. W. Wallace, [*Shear-Flexure Interaction Modeling for Reinforced Concrete Structural Walls and Columns under Reversed Cyclic Loading*](https://apps.peer.berkeley.edu/publications/peer_reports/reports_2015/webPEER-2015-12-kolozvari.pdf#page=103), PEER Report 2015/12, Appendix B.3, printed pp. 90–91, lists a ConcreteCM web peak of 8.09 ksi and a strain of −0.002371 for specimen RW-A15-P10-S78. The translated 55.779 MPa value belongs to that specimen.
2. The four-input [PlasticDamageConcretePlaneStress constructor, §3.1.9.28](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html) uses default plasticity and damage parameters. In this test the compression input sets the onset threshold. Further loading raises the stress. Passing the PEER peak as the threshold produced a free-lateral peak of 99.278 MPa. Simply replacing that fourth argument by 45 MPa would still allow hardening.
3. The [numerical fit](m6_wall_law_calibration.py.md) solves for the threshold and Bn to reproduce the requested peak and strain. For the V161 web, the elastic modulus in kPa, Poisson ratio, tension in kPa, compression threshold in kPa, β, Ap, An and Bn are approximately `33541020, 0.2, 2315.24571, 42615.104845, 0.6, 0.5, 2, 1.221076754`. Use the computed command at full precision. The [earlier web-only fit](m6_web_law.py.md) targeted the PEER specimen and must remain separate.

**Strength basis still needs confirmation.** All 275 archived cage entries use a nominal **36 MPa cylinder** strength and 0.002 strain in the separate Mander sensitivity calculation. They supply seven confined peak pairs and no ultimate strain. The wall override targets **45 MPa** outside the cages. Review the concrete test basis, boundary dimensions, hoops and reinforcement before treating these as calibrated properties. The source audit also reports a different boundary-map model fingerprint despite successful area reconciliation. Retain the archived distinction. No cube-to-cylinder conversion occurs here.

## Reproduce the native check

Use a fresh Python process with OpenSees 3.8.0 and the source checkout pinned by the [audit](m6_wall_audit.py). The test wipes its domain between paths. Supply a new output directory on each run.

```powershell
$direct = Join-Path $env:M6_OPENING_ROOT "Load_Path/Step_Trials/Direct"
$output = Join-Path (Split-Path $env:M6_OPENING_ROOT) "Web_Review/Paths"
python -B -m tools.kobe_recovery.m6_wall_paths $direct --worker-repo $env:KOBE_WORKER_REPO --output $output
$env:M6_WALL_PATH_TEST = "1"
python -B -m pytest -q -p no:cacheprovider tests/test_m6_wall_paths.py
```

The CLI rejects changed inputs against the original audit lock. It reads the common M6 assignment from Direct, collects the eight numerical arguments per concrete matrix from `m6_wall_trial.sections(..., "fitted", ...)` and groups the 3,000 boundary sections by peak and arguments. The remaining 1,250 panels use the web material. The same web matrix also forms both covers on boundary panels. The coupon excludes the steel layers.

Each [unit quad](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/Quad.html) has four plane-stress integration points and 1 m² loaded faces. A fresh monotonic compression test checks each peak at 2,000 increments to the specified strain. Two independent numerical paths then use 1,000 and 2,000 equal increments per leg. The turning points below are study choices, with tensile strain positive.

- **Reversals.** Prescribe horizontal strain on the right face as multiples of the absolute peak strain, `0, −0.5, +0.04, −1, +0.04, −1.5, +0.04, −1, 0`. The top two nodes are free vertically. The signed trapezoidal stress–strain work includes any stored energy at the endpoint.
- **Equal biaxial compression.** Impose equal horizontal and vertical strains from zero to twice the negative target. An unloaded auxiliary equation connected only to the fixed origin lets BandGeneral handle the fully prescribed quad. The script checks zero motion of that equation and verifies the expected nodal forces and stresses of the quad at every step.

`Report.json` records model, code and raw output hashes, the actual arguments, equilibrium discrepancies and peak values calculated at full resolution. `Curves.csv` samples each leg at 100 intervals for plotting. Missing reports indicate an incomplete run. Stress in the CSV is signed MPa. Peak compression values in the report use positive magnitudes.

## M6 test results and limits

The following changes compare the maximum absolute difference in signed stress at matching stations divided by each matrix's requested uniaxial strength. They measure sensitivity to strain increments, independently of tower time-step sensitivity.

| Web path | Finer run peak, MPa | Maximum change |
| --- | ---: | ---: |
| Free-lateral monotonic | 45.0000 at −0.002683 | Single resolution here |
| Free-lateral reversals | 45.0178 | 0.0845% |
| Equal biaxial compression | 52.2000 | 0.1317% |

After the excursion to −1.5 times the target strain, the web matrix carried 18.906 MPa on returning to −0.002683, compared with 45.000 MPa on first loading. Across all eight matrices the largest matched change was 0.580%. The [earlier monotonic study](m6_wall_trial.py.md) found a small pre-peak stress decrease near the damage threshold at a coarser resolution. Large strain increments still warrant investigation.

The 1.16 ratio of equal-biaxial to uniaxial strength is built into the [OpenSees 3.8.0 source, lines 118–126](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L118-L126). It is consistent with the abstract of H. Kupfer, H. K. Hilsdorf and H. Rusch, [“Behavior of Concrete Under Biaxial Stresses”](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=7388&m=details), *ACI Journal Proceedings* 66(8), 1969, pp. 656–666, [DOI 10.14359/7388](https://doi.org/10.14359/7388). Crossref confirms title, year and DOI. The ACI abstract supplies the authors and the equal-compression comparison. This path verifies the implemented law. It cannot independently validate the project's concrete.

The imposed cycles are numerical probes. Mixed shear and tension, post-cracking energy regularization, rotating stress directions, shell bending, joint transfer, specimen reproduction, ETABS equivalence and NBC acceptance remain outside their scope.
