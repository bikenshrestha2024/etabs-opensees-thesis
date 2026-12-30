# Wall comparisons for M5 Kocaeli XY

**Only the L5R40 model produced the forces.** The 2.125–9.625 s window contains 3,161 recorded states including gravity. The analysis assumes shared nodes and perfect bond. Each of 375 cuts retains the original signed contributions of the reinforced concrete shells, central plate and jamb links at every accepted state. Their sums reproduce all six cut actions. The 50 storey checks use the original directional storey forces. No alternative has been solved.

## Wall46 candidate for a separate trial

| Storeys | Gross at Y12 | Gross elsewhere | Central plate | Horizontal bars each face |
| --- | ---: | ---: | ---: | --- |
| 1–3 | 800 | 700 | 80 | D20 at 100 |
| 4–5 | 800 | 700 | 55 | D20 at 100 |
| 6–13 | 800 | 700 | 36 | D20 at 100 |
| 14–25 | 650 | 650 | 36 | D20 at 125 |

All dimensions are in mm. Keep M45, Fe550 and the project plate yield assumption of 345 MPa. Use D12 at 100 vertically on both web faces of Y12 through storey 13. Keep all other vertical assignments and existing end bars. Steel per unit length is maintained or increased. Gross area equals plate plus net RC area. The idealized wall strips add 10.20 m³ of plate and 278.26 m³ of RC, excluding changes in reinforcement mass. Rebuild mass, stiffness, modal response and member demand before evaluating the alternative. Short connected returns, confinement, cyclic response, coupling and frame redistribution remain outside this comparison.

The original 34 net RC stress flags occur on 33 piers. Eleven plate interaction flags occur on eight different piers at storeys 1–3. The smallest whole-mm plate thicknesses meeting the interaction reference on the original forces, without reducing the assigned plates, are 74, 65 and 58 mm respectively. A single 80 mm lower band simplifies this test. At unchanged 600 mm gross thickness it leaves less concrete and adds a stress flag at Y6 on storey 3. Uniform 55 mm gives 38 stress flags and 11 interaction flags.

At 5.5675 s the storey 13 Y12 cut at 48 m carries −20,938.230 kN, consisting of −14,657.490 kN in the RC shells, −6,280.740 kN in the plate and zero in the links. M45 requires more than 734.210 mm net concrete for this stress comparison. At 700 mm gross with a 36 mm plate, M55 gives **1.000177901**, which remains over the limit even though three decimals display 1.000. At 800 mm gross M45 gives 0.961008. Y6 then governs storey 13 at 0.969048. The Wall46 peak net RC ratio is 0.970527 on storey 6, the peak interaction reference is 0.920093 on storey 6 and the largest mesh ratio is 0.912298 on storey 13.

## Reading the comparisons

* L5R40 uses 600 mm gross, M45 and plates of 55 mm through storey 5 and 36 mm above. Uniform55 and Uniform80 change only the plate thickness. PlateOnly changes only the first three storeys to 80 mm.
* M55Check and Grade600 use the Wall46 plate and horizontal schedule with the original vertical bars. M55Check uses 700 mm M55 through storey 13 and 650 mm M45 above. Grade600 keeps 600 mm gross and substitutes M80 through storey 13 and M50 above. The high-strength case is an arithmetic sensitivity. Its constitutive behavior and the applicability of the strength formulas require separate review.
* The RC comparison uses |Vrc| divided by 0.8 times pier length times net RC thickness, against 0.62√fck. At or above this reference, the area of horizontal steel is unresolved. Otherwise, apply the project Annex A shear calculation on net RC, with the 0.25% mesh floor on gross area. This check gives no additional composite capacity.
* The plate shear denominator is 0.9 × 0.6 × 345 × plate area. The project whole-pier and storey screens use 1.3 times the respective total shear against the plate denominator. The in-plane interaction reference uses simultaneous plate forces and the larger of absolute shear utilization and |M|/Mp + (N/Np)², with shear-reduced yield stress. The maximizing step is recalculated after each thickness change. Ratios apply to this diagnostic only.
* Alternatives.csv lists seven comparisons. Storeys.csv locates baseline and Wall46 peaks. Critical.csv gives original flag instants. Candidate peak times can differ. Governing.csv lists the signed forces at each option’s governing time. Sources.csv pins the input files below the local outputs directory.

## Reproduction

Use the application root and the completed local Study42 and Study45 evidence. Run Python with assertions enabled. The check validates five tables byte for byte. Omitting the check flag creates missing tables in the local Study46/Wall folder and verifies existing files.

```powershell
& D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 ../outputs/Study46/Wall/test_wall46.py
& D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 ../outputs/Study46/Wall/wall46.py --check
```

Repository methods are in components/nonlinear_time_history/composite_shear.py, wall_steel_plates.py and aci_wall_shear.py, with the RC formula in components/nbc105/annex_a_rc_detailing.py. Independent evaluation with the existing RC and plate functions agreed within 7 × 10⁻¹⁶ for the 2,625 option and cut pairs.
