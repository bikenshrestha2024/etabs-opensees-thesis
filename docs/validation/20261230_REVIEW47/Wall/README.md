# M5 elastic wall response

The storey 13 peak wall shear increases more than the building maximum. Both variants retain the L5R40 600 mm wall with 55 mm central plate through storey 5 and 36 mm above. Both widen 56 receivers. A retains 406.4 × 20 mm CHS and B uses 508 × 18 mm CHS. All three models have zero dampers.

| P2.1, Y eccentricity minus | L5R40, kN | A, kN | B, kN | A change | B change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Storey 2 bottom | 8,911.37 | 8,954.42 | 8,963.90 | +0.48% | +0.59% |
| Storey 2 top, building maximum | 9,714.32 | 9,761.40 | 9,770.17 | +0.48% | +0.57% |
| Storey 13 top | 8,897.55 | 9,067.57 | 9,747.06 | +1.91% | +9.55% |

At storey 13, the change from A to B alone raises P2.1 top shear by 7.49%. B also raises the storey 13 peak in-plane moment at P1.1 by 5.77% from L5R40. These are elastic ULS envelopes. They provide no concurrent steel and concrete force split, interaction check or nonlinear acceptance. The separate Wall46 section alternative is outside this comparison.

The recovery reads only the completed Stage 46 A and B files and the previously verified L5R40 envelope. It checks the variant build, model, configuration, job receipts, original status files, full dead plus live gravity, active seismic weight, 32 supports, 96 modes, force scaling and independent displacement scaling. Each variant has six eccentric spectra and 25 storeys × two faces × nine wall lines. The project recovery checks 3,400 paired steel and concrete shell cells, net areas, signed modal balance and CQC against the saved tables. It takes P2.1 from the centre shell family at (12,9) and the other eight from named lines. Each N, V and M magnitude has its own governing case. The largest recorded modal cut residual is 0.00000756 kN.

The A and B folders each hold WallLines.csv and Sources.csv. Compare.csv gives group maxima from the three models. Run check47.py offline with assertions enabled to verify the five extracts. The single-threaded recover47.py adapts Study41/recover_studio.py and uses tools/preview50_wall/recover.py from the repository root. It requires the original local inputs and fresh destinations under outputs/Study47/Wall. It refuses to repeat an existing recovery.
