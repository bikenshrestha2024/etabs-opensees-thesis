# Trial 1 plate interaction at every accepted state

[Offline calculation](../../../../validation/20261230_FVD_T1/plate.py) · [Plate model](../../../components/nonlinear_time_history/wall_steel_plates.py.md) · [Member histories](../../../components/nonlinear_time_history/member_histories.py.md)

Run from the repository root, specifying an unused output directory. The source folders are read only.

```powershell
python -B docs/validation/20261230_FVD_T1/plate.py ../outputs ../outputs/FVD_T1/PlateCheck
```

## Scope

The four pinned completion receipts identify the common Trial 1 M0–M3 Loma Prieta XY ULS intervals, 4.355–9.855 s of the record. Only M2 has dampers in this set. Every pier has one centred plate within a 600 mm gross wall, with 55 mm steel in storeys 1–5 and 36 mm above. The data reflect the model's shared shell nodes, ideal full bond and rigid transfer at the assigned nodes. A cut at the top of a partial-height panel belongs to that same storey. Each storey has 15 cuts on nine piers.

The stored 0.02 s member samples are checked against all twelve matching total and plate channels of the signed actions, after rounding to the sample precision. At every accepted instant, all six total components must equal the sum from the net RC, embedded steel and links. The two recorders also have to reproduce the signed shear components and times at the 375 peak total shears in each run. Ratios use concurrent forces. The peak combined reference need not occur at peak shear.

## Calculation

For each cut, take the absolute plate shear V and axial force N in kN, absolute in-plane plate moment M in kN m, length L and plate thickness t in mm. Define v = 1,000 V/L, n = 1,000 N/L and m = 4,000,000 M/L² in N/mm. Use Fy = 345 MPa and φ = 0.9. The project compares

- shear with v/(0.6 φ Fy t)
- axial force and moment with (n/x)² + m/x, where x = √((φ Fy t)² − 3v²).

The larger is the reported reference. The calculation stops if shear exhausts the square root. It reproduces the project [elastic_use function](../../../../../components/nonlinear_time_history/wall_steel_plates.py), an idealized rectangular section comparison applied to nonlinearly recovered forces. An interaction above unity identifies a condition for review. It does not measure accumulated J2 plastic strain, local failure or loss of composite action.

Under unchanged forces, equality in the interaction expression gives x = (m + √(m² + 4n²))/2. The smallest thickness satisfying both comparisons is max(√(x² + 3v²), v/0.6)/(φ Fy). Re-evaluation at the largest required thickness for each cut must give unity. The estimates keep steel forces fixed while changing the denominator. In a changed wall, steel displaces concrete and changes stiffness, weight and force sharing. A new matched building analysis would be needed before selecting any change.

## Tables

| CSV | Meaning |
|---|---|
| PlateSummary | One peak per layout. Sampled and complete peaks have independent locations and times. The six signed forces and share describe the complete peak. `shear_at_peak` is concurrent. `max_shear_ref` is the largest shear-only ratio anywhere in the interval. |
| PlateFlags | One row per cut over unity. Several rows can describe the same pier. The sampled maximum is local to the cut. |
| PlateFloors | The governing interaction cut, maximum shear ratio and fixed-force thickness bound on each storey. Each quantity has its own maximum. |
| PlateSource | Motion, model, recorder and completion digests for each layout. |

`state_index` starts at zero with gravity. Record seconds include the start offset. `plate_pct` is the signed plate shear divided by the total shear at the interaction peak, left blank for near-zero totals. It may fall outside 0–100% when other components act in opposition. The code never assigns this ratio to another instant.

`ref_335` changes only Fy. `ref_phi1` changes only φ to 1. The 65 and 70 mm cases change only the first storey. `S1_70_S2_60` changes the two lowest storeys, retaining 55 mm on 3–5 and 36 mm above. The suffix `_335` applies the lower strength sensitivity. All of these are fixed-action comparisons. The FVD sizing and nonlinear run inputs remain unchanged.
