# Annex B seismic steel detailing checks

| Printed reference | Calculation | Required evidence |
| --- | --- | --- |
| B.2.1–2.3, p. 86 | Listed or equivalent grade, test thresholds, plastic or compact classification and expected yield | Specified grade and section class, equivalent-grade tests where applicable, measured expected yield when available |
| B.3.1, p. 87 | Bolted or fillet-weld resistance against 1.1 times the material overstrength factor times connected-member plastic resistance | Connection type, resolved direction, compatible resistance units and distinct bolt and weld force paths |
| B.6.1.1, p. 93 | Ordinary concentrically braced X, V or inverted V layout and KL/r bounds | Governing buckling direction, brace section, effective length and strength. K layout fails |
| B.7.1.1–7.1.4, pp. 95–97 | Short, intermediate or long eccentric I-link checked against absolute inelastic rotation in radians | Verified eccentric steel I-link, orientation, axial-adjusted moment and shear capacities, vertical-link end moment ratio and rotation demand |

The expected yield uses measurement when supplied or 1.25 times specified yield under B.2.2. The I-link limit uses 0.08 rad for short links, 0.02 rad for long links and linear interpolation between thresholds. SHS outriggers, BRBs and FVDs require their own model and component checks. Full member and connection design remains an engineering evidence requirement. [Official Annex B](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=104) · [Tests](../../../../tests/test_nbc105_annex_ab_source_checks.py)
