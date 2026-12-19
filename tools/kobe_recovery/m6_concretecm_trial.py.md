# Isolated ConcreteCM trial

Run [m6_concretecm_trial.py](m6_concretecm_trial.py) in a **separate Python 3.12 process** from the repository root. Replace the placeholder with the private M6 folder. The script reads one receipt, works inside a temporary directory, wipes the process-local OpenSees domain before and after each material, and prints JSON to stdout.

```text
python -B -m tools.kobe_recovery.m6_concretecm_trial "<M6_Edge_Kobe>/XY_02/Confined_Wall_Panels.json"
python -B -m tools.kobe_recovery.m6_concretecm_trial "<M6_Edge_Kobe>/XY_02/Confined_Wall_Panels.json" --repeat
python -B -m unittest discover -s tests -p test_m6_concretecm_trial.py -v
```

The script reads the peak, strain, modulus and compression shape of element 106116, wall 16. Other parameters come from the [PEER 2015/12 Appendix B.3 web card](../../components/sections/verified_source_values.py#L6548-L6559) through the same [argument order](../../components/validation/parameter_studies.py#L8) as the confinement factory. Compression is negative. Stress and tangent use kN/m² after one MPa conversion.

Both fresh materials commit **−500, 100, −200, 200, −300, 300, 280, 290, 285, 288** microstrain. Both also try −199 immediately before 200 without committing it. Only B tries −299 immediately before 300 without committing it. The [separate trial and commit commands](https://github.com/OpenSees/OpenSees/blob/master/SRC/interpreter/OpenSeesUniaxialMaterialCommands.cpp#L872-L916) are essential. The combined `setStrain` command commits each call.

The comparison rejects nonfinite results and any disagreement in the first nine stress and tangent pairs. It reports the signed final stress difference A minus B. A corrected implementation could return zero. The tests check the input convention, committed sequence, extra trial and comparison logic independently of native OpenSees.

## Observed on Windows

Three independent launches using native 3.8.0 gave identical results with receipt SHA-256 `f6b241ae71a8764ac0960c6d38d5b45e4a8994890798192389a07142055b3df5`.

| Path | Stress at 288 µε (kN/m²) | Tangent at 288 µε (kN/m²) |
|---|---:|---:|
| A | 904.841454 | −25,041,819.616 |
| B | 567.597980 | −137,456,310.755 |

The 337.243473 kN/m² difference shows that the discarded trial affects this material response. The strain sequence is synthetic. The test contains no FSAM, shell, damping, dynamic integration or building solve. See the [material review](m6_material_review.md) for the limits on attribution.

## Identical path check

`--repeat` runs a separate test with **100, 80, 90, 85, 88** microstrain, one trial and one commit per step. Each of 24 repetitions begins with a fresh domain and material in the same process. The JSON preserves all 24 final stresses, with nonfinite values represented as strings. Relaunch the command in fresh processes to check variability.

Across six launches all 24 copies agreed through step four in each process. The numbers of distinct final stresses were 1, 1, 3, 1, 1 and 2. The third launch included 1.00709 × 10²⁴³ kN/m². In the sixth, 13 copies gave 695.123876 kN/m² and 11 gave 1.51352 × 10¹⁷ kN/m². These are numerical outliers. Their occurrence and magnitude vary between processes. A single clean launch is inconclusive.
