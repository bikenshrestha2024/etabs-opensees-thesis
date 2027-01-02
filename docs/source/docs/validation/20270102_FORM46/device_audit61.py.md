# Form 46 · Saved steel brace and damper histories

[Audit code](../../../../validation/20270102_FORM46/device_audit61.py) · [Form 46 evidence](../../../../validation/20270102_FORM46/README.md)

## Evidence and reproduction

From the repository root, import `device_audit61` from `docs/validation/20270102_FORM46` and call `audit(Path("../outputs"))`. The function returns rows and writes nothing. It follows the 55 archived identities in the hash-checked Plate61 file. For each job it requires one completion marker, matching identity, layout, record, orientation, interval, model, accepted states and clock. It reads the closed histories one interval at a time. No solver or queue is involved.

Eight M0 intervals contain neither family. Of the other 47 intervals, 39 have braces and 23 have fluid viscous dampers. M4 and M6 contain both. Counts describe repeated observations of devices across windows. Each row's Count gives the number of legs checked, except damper_groups, which counts storey and direction combinations. Group rows compare all published quantities including source identifiers, design margins and percentage of input work.

Of 611 rows, 472 match the published checks or saved recorder values at their respective precision. Fifteen brace reference ratios could be recomputed from histories but lacked individual published reference pages. The 124 Review rows flag additional diagnostics and outstanding evidence. Agreement establishes arithmetic consistency only. A reference ratio above one can still match. These are short windows and the peak values in different rows need not be simultaneous.

## Circular steel braces

The audit checks 2,296 leg histories against their individual envelopes and the extrema of the native local force at end I with reversed sign. Positive force is tension. The largest rounding difference was 0.0005 kN. The model uses a 406.4 × 20 mm tube, 345 MPa nominal yield, 200,000 MPa elastic modulus and 4.84149 m workpoint length. The nominal references use the [project CHS calculation](../../../../../components/nbc105/reinforcement_design.py) with imperfection factor 0.34. Peak compression and tension exceed their respective nominal references in 36 and 24 intervals. They identify entry into the nonlinear range.

| M1 Northridge action | Demand | Reference | D/C |
|---|---:|---:|---:|
| XY compression, leg 1238 | 8,321.05 kN | 7,523.03 kN | 1.10608 |
| XY tension, leg 1238 | 8,570.63 kN | 8,375.99 kN | 1.02324 |
| XY shortening beyond the offset, leg 1232 | 19.61724 mm | 50.34135 mm | 0.38968 |
| YX extension beyond the offset, leg 1233 | 6.53331 mm | 33.63019 mm | 0.19427 |
| XY deformation range including zero, leg 1232 | 35.46879 mm | 152.67002 mm | 0.23232 |

The deformation calculation uses the saved expected-yield multiplier of 1.25. Subtracting the expected elastic offsets of 9.30966 and 10.43946 mm from peak total shortening and extension gives proxies for plastic deformation. The audit checks the project's unmodified life-safety limits. The existing-building comparison requires independent review of the connection, gusset rotation, material and applicability. The assumed expected tensile yield is 10,469.99 kN. The largest observed 8,570.63 kN alone cannot establish connection capacity. [ANSI/AISC 342-22 Table C3.4 and §C7](https://www.aisc.org/globalassets/aisc/publications/standards/a342-22w.pdf#page=70) · [ANSI/AISC 341-22 §F2.6c for a qualifying SCBF](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=129)

The [project fracture model](../../../../../components/nonlinear_time_history/buckling_braces.py) applies a range estimate from [Ashwin Kumar and Sahoo, 2018](https://www.sciencedirect.com/science/article/pii/S0263823117313873). The model KL/r of 35.39 falls below the fitted range starting at 50. The maximum cumulative end travel of 134.823 mm includes elastic cycling. Neither the range nor total travel establishes low-cycle fatigue life. Verify representative cyclic tests, local strain, degradation and end details.

## Fluid viscous dampers

Across 600 leg histories, all 60 storey and direction groups reproduced the published values. The terminal speed peaks at 0.108251 m/s, while the implied dashpot speed peaks at 0.098667 m/s. For the series model with no gap, use the signed speed implied by force magnitude and exponent. The spring displacement is F/K. Remove its change from the recorded terminal travel to estimate dashpot movement from the initial state. K is 362,478.461 kN/m, C is 5,200 kN(s/m)^0.4 and the exponent is 0.4. [OpenSeesPy ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html)

M2 Kocaeli XY governs force at 2,059.07 kN before margins. Applying 1.15 × 1.3^0.4 gives 0.87665 of the assumed 3,000 kN rating. M2 Northridge XY governs terminal travel at 27.743 mm. The project allowance of 1.3 times travel plus 10 mm uses 0.36853 of 125 mm. The largest implied dashpot movement is 26.133 mm. Actual piston stroke, qualification, thermal limits and hardware remain open. The manufacturer's general range cannot qualify a particular device. [Taylor Devices seismic dampers](https://www.taylordevices.com/wp-content/uploads/Seismic-Damper-Building-Flyer.pdf)

Use kN, metres and seconds. Signed terminal work integrates F du by trapezoids. This is the quantity in the published damper energy field. A second integral uses terminal power Fv over accepted time steps. Compare that integral with the estimated dashpot dissipation and change in spring energy F²/(2K). For M6 Northridge XY the two terminal integrals are 2,795.195 and 2,795.339 kJ. Dashpot dissipation is 2,716.044 kJ, spring change is 79.244 kJ and the time-integral residual is 0.050 kJ. The largest absolute residual relative to terminal power integrated over a window is 0.00253%. Direction, sign and manufacturer qualification still require independent evidence.
