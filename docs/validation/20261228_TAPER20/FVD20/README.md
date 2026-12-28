# Loma Prieta · Damper work at the recorded P36 motions

**Retain 5,200 for the running study.** For an isolated M6 follow-up, test 5,700 at floor 13 and 4,700 at floor 25 alongside the unchanged case. This split increased the calculated dashpot work by 1.69% in XY and 1.59% in YX with the same 40 devices and the same total Cd. The peak vertical force transmitted by a pair to the beam also increased. The small work gain alone cannot establish better building performance.

**Reading the forces.** Studio's M6 values of **1,897 kN in XY and 1,741 kN in YX** are the recorded maximum absolute forces of an individual leg. The larger 2,423 and 2,223 kN figures apply a project sizing allowance to those forces. Only the unchanged case has recorded structural response. All alternatives use prescribed motion from that case.

## What changed in M6

Each floor has eight X legs and twelve Y legs. Coefficients in the first column are per leg, in kN/(m/s)^0.4. The study holds the sum at 208,000. The two values in each result column are **XY / YX**. Force and beam demands are separate peaks over all devices and times.

| Cd at 13X, 13Y, 25X, 25Y | Dashpot work (kJ) | Change in work | Peak leg (kN) | Leg with sizing allowance (kN) | Peak pair horizontal (kN) | Peak pair vertical (kN) |
|---|---:|---:|---:|---:|---:|---:|
| 5200, 5200, 5200, 5200 | 2670.2 / 2414.7 | 0 / 0 | 1897 / 1741 | 2423 / 2223 | 2287 / 2097 | 530 / 427 |
| 5800, 5200, 4600, 5200 | 2687.3 / 2434.1 | +0.64% / +0.80% | 1897 / 1741 | 2423 / 2223 | 2287 / 2097 | 530 / 427 |
| **5700, 5700, 4700, 4700** | **2715.3 / 2453.0** | **+1.69% / +1.59%** | **1927 / 1760** | **2461 / 2248** | **2237 / 2046** | **556 / 446** |
| 6300, 6300, 4100, 4100 | 2748.8 / 2476.1 | +2.95% / +2.54% | 2098 / 1935 | 2680 / 2472 | 2448 / 2247 | 594 / 473 |
| 6400, 6300, 4000, 4100 | 2749.7 / 2477.0 | +2.98% / +2.58% | 2098 / 1935 | 2680 / 2472 | 2457 / 2247 | 594 / 473 |

- **Load path.** At 5,700 / 4,700, the XY peak leg shifts from floor 25 device 710030 at 7.240 s to floor 13 device 710013 at 9.155 s. The YX peak moves from 710039 at 9.68672 s to 710020 at 9.735 s. For XY the largest vertical component at a paired apex, node 4661, increases from 530 kN at 7.2475 s to 556 kN at 7.255 s. The X-only change in the second row leaves the overall envelopes unchanged but lifts the 13X peak leg from 1,666 to 1,850 kN in XY. Review local forces even when the overall maximum holds.
- **Travel.** All M6 options have the same prescribed end travel of 24.04 / 18.30 mm, or 41.25 / 33.79 mm with the project allowance. Removing elastic spring extension from end motion gives implied peak piston travel of 22.15 / 16.57 mm at the baseline and 21.91 / 16.37 mm at 5,700 / 4,700. These values exclude gravity offsets and installation allowances.
- **Participation.** Baseline dashpot work represents 6.27% / 7.74% of the signed energy input in these windows. The proposed split adds 45.16 / 38.31 kJ at the imposed velocities. Its gain is a percentage of baseline dashpot work. A new coupled analysis is needed to recalculate input energy, drift, roof displacement, base shear, local member demands, brace interaction and actual device motion.
- **M2 and M4.** Neither single-floor layout benefited in both orientations from any tested redistribution. M2 with 5,500 X and 5,000 Y gained 0.64% in YX but lost 0.49% in XY. M4 with 4,900 X and 5,400 Y gained 0.76% in XY but lost 0.035% in YX. Both retain 5,200 as comparator. Each has 20 devices at floor 13, total Cd 104,000.

## How the options were ranked

The calculation compares each layout to itself for the Loma Prieta ULS windows from 4.355 to 9.855 s in XY and from 4.355 to 11.855 s in YX. The orientations have different durations. The smaller of the two percentage gains in dashpot work determines rank. The comparison keeps each pair symmetric and groups devices by floor and axis. It covers every combination of Cd from 4,000 to 6,400 in steps of 100 with the original weighted sum. There are 4,073 M6 options and nine each for M2 and M4, including the unchanged settings. Equal coefficient totals say nothing about cost or available products.

The [project damper sizing method](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/sections/damper_sizing.py) uses 1.15 × 1.30^0.4 × peak leg force against 3,000 kN. Travel uses 1.30 × peak end travel + 10 mm against 125 mm. Both ratings are study assumptions requiring manufacturer confirmation. For the shortlist I left an additional 10% of these assumed ratings unused in both orientations. This preference is discretionary. It retained 3,128 of 4,073 M6 options. The unrestricted best M6 split of 6,100, 6,400, 4,000, 4,200 gains 3.34% / 2.61% at 90.53% force use. Among the retained choices, I also limited each Cd change to 10% for a conservative first trial. A separate option holds the peak leg and paired horizontal and vertical envelopes at or below their original values in each orientation.

## Calculation and verification

The [OpenSeesPy ViscousDamper reference](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) describes the Maxwell spring and dashpot in series. The [OpenSees material source](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/uniaxial/ViscousDamper.cpp) uses an interpolated terminal velocity. The independent replay extends the [project velocity integration method](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/tools/kobe_recovery/suite_devices.py) to the actual variable accepted time steps. It uses kN, m and s.

1. At every leg, begin at zero force and use its measured original-axis terminal speed v. Integrate dF/dt = K × (v − v_d), where v_d = sign(F) × (|F|/Cd)^2.5, K = 362,478.461 kN/m and α = 0.4. Use linear interpolation of speed and two fourth-order Runge–Kutta substeps per accepted interval. Retain original timestamps and signs. The stored force does not drive the replay.
2. Integrate F × v_d in time to obtain dashpot work. Independently integrate F against measured end displacement u and remove the change in F²/(2K) to check energy closure. Implied piston displacement is u − F/K. The maximum absolute discrepancy between the two work estimates was 0.00534 kJ per device across all coefficients.
3. For the two legs meeting each beam at a common node, form simultaneous |F₁ − F₂| × 3/L horizontally and |F₁ + F₂| × 3.8/L vertically with L = √(3² + 3.8²) m. These are projected device contributions only. Beam capacity checks require simultaneous framing, inertia and other actions. The [device recorder](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nonlinear_time_history/device_recording.py) uses gravity-relative end motion and flags force signs as unverified.
4. Across 160 recorded histories and 442,900 device states, the largest absolute force mismatch at Cd 5,200 was 0.00000967 kN. The largest individual relative work mismatch was below 0.00000042%. Halving the replay integration step changed forces by less than 0.000194 kN at every tested Cd. Agreement tests the numerical replay only.

## Files and limits

- [baseline.csv](baseline.csv) records the model, record, installation, history and device fingerprints for all six completed windows, with numerical errors. The original LP17 manifest supplies the base hash. The script verifies the device, building and model hashes and compares the registered record identity to each completed summary.
- [by_group.csv](by_group.csv) lists 400 replay groups. A force or travel ID is the device tag. An apex ID is the shared node tag. Times include the start offset into the original earthquake.
- [shortlist.csv](shortlist.csv) contains the selected comparisons. Different criteria may select identical settings. [splits.csv](splits.csv) lists all 4,091 options, rounded to nine significant digits after ranking. Fields named design_force and design_travel include the project allowance. All peaks are sampled at saved steps.
- Run `python -B redistribute.py PATH_TO_Depth650_4000/Cases PATH_TO_LP17 NEW_OUTPUT_DIRECTORY` with Python 3.12 and NumPy. The script reads only completed Loma Prieta records, FVD cards and model data plus LP17's Loma_manifest.csv and Loma_energy.csv. It uses one numerical thread with below-normal priority on Windows.
- These results apply to Depth650 P36 with beam axial multiplier 0.00001. They do not transfer to Taper17, the 1.0 beam axial test, or other earthquakes. The early incomplete steel plate channels remain separate from device history coverage. The study cannot qualify a damper, connection or building. Check both orientations in a coupled run before any decision to adopt a split.
