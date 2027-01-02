# Direction and scale factor of the eight earthquakes

**Both directions are right, and the scale factor of every run is 1.00.** Checked on 2 January 2027 with the 35 finished short runs.

| Run | In X | In Y |
|---|---|---|
| XY | component A | component B |
| YX | component B | component A |

- OpenSees records the ground motion it applies. In all 35 runs this equals the record to 0.0 %. With the two components swapped the difference would be more than 100 %.
- The records are in g, and the runs multiply them by 9.81 to get m/s². No other factor is used.
- The factor is 1.00 because the 16 files are already matched to the target spectrum C(T) / Ωu of NBC 105:2025 main code §9.3.2.2(a), p. 46: soil C, Z = 0.35, I = 1.0, Ωu = 1.4.
- The factor that would still be needed is 0.963 to 1.001, inside the allowed range of 0.33 to 3 of §9.3.2.2(c), pp. 46–47.
- The range that counts goes from Tn = 0.143 s (90 % of the mass) to √Rμ × T1 = 4.31 s, §9.3.2.2(b). T1 is the longest period of all layouts, 2.304 s.
- The analysis step is 0.0025 s. NBC 105:2025 main code §9.3.2.4, p. 47 allows up to 0.005 s here.

![Spectra of the eight pairs](Spectra.png)

| Earthquake | Component | Largest acceleration (g) | Mean of record / target | Lowest | Highest | Factor still needed | Factor taken |
|---|---|---:|---:|---:|---:|---:|---:|
| Gorkha | A | 0.295 | 1.030 | 0.94 | 1.31 | 0.963 | 1.00 |
| Gorkha | B | 0.369 | 1.009 | 0.94 | 1.30 | 0.991 | 1.00 |
| Landers | A | 0.326 | 1.006 | 0.91 | 1.28 | 0.988 | 1.00 |
| Landers | B | 0.353 | 1.006 | 0.94 | 1.16 | 0.997 | 1.00 |
| Northridge | A | 0.379 | 0.999 | 0.94 | 1.05 | 1.001 | 1.00 |
| Northridge | B | 0.418 | 1.001 | 0.93 | 1.21 | 0.996 | 1.00 |
| Kobe | A | 0.265 | 1.020 | 0.92 | 1.40 | 0.968 | 1.00 |
| Kobe | B | 0.281 | 1.009 | 0.91 | 1.16 | 0.994 | 1.00 |
| Kocaeli | A | 0.346 | 1.007 | 0.90 | 1.17 | 0.993 | 1.00 |
| Kocaeli | B | 0.325 | 1.037 | 0.94 | 1.29 | 0.970 | 1.00 |
| Chi-Chi | A | 0.377 | 1.017 | 0.92 | 1.16 | 0.979 | 1.00 |
| Chi-Chi | B | 0.346 | 1.004 | 0.94 | 1.06 | 0.996 | 1.00 |
| Hector Mine | A | 0.345 | 1.002 | 0.94 | 1.09 | 1.000 | 1.00 |
| Hector Mine | B | 0.337 | 1.021 | 0.90 | 1.23 | 0.977 | 1.00 |
| Loma Prieta | A | 0.294 | 1.023 | 0.91 | 1.28 | 0.976 | 1.00 |
| Loma Prieta | B | 0.340 | 1.007 | 0.92 | 1.12 | 0.993 | 1.00 |

## Open

The scale factor used inside SeismoMatch before the matching is not in the exported files. §9.3.2.2(c) and (d) also ask for it, so it has to come from the saved SeismoMatch session.

## Files

[Records.csv](Records.csv) has the table above, [Applied.csv](Applied.csv) the comparison for every run and [Spectra.csv](Spectra.csv) the curves. [record_scaling.py](record_scaling.py) writes them from the records and the finished runs. The run form shows the same values in the tabs *Run queue* and *NLTHA curves and values*. The records themselves are not in this repository.
