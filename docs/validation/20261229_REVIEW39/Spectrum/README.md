# Motion coverage | Review 39

**The stored period grid covers the older models. Motion qualification remains open.** The U55R39 M5 assembly has no solved modal results. No period from P36 or Preview50 is assigned to it.

| Basis across M0–M6 | Tn to √Rμ T1, s | Sampled periods | Worst deficit | Worst excess |
|---|---:|---:|---:|---:|
| P36 linear ULS | 0.262246–4.482787 | 78 | −9.11% | +40.29% |
| P36 nonlinear initial | 0.154867–4.416441 | 102 | −13.06% | +40.29% |
| Preview50 linear ULS | 0.171196–4.407069 | 98 | −13.06% | +40.29% |

[NBC 105:2025 §§9.3.2–9.3.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=69) sets the target at C(T)/Ωu. With the project inputs Soil C, Z = 0.35, I = 1.0, Ωu = 1.4 and Rμ = 3.5, the [§4.1 site spectrum](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=42) reproduces all 144 saved target ordinates to 1e−12 g. These project inputs require site and system confirmation. The table uses the lowest 90% mass crossing period and highest global fundamental period for each family. M0 and M2 need Y mode 61 in Preview50 and Y mode 65 for P36 nonlinear initial conditions. The P36 initial audit expanded its eigen extraction from 40 to 60 to 80 modes on those layouts.

**Waveform checks.** All 16 matched-file hashes agree with the registered 5%-damped full-record pseudoacceleration curves. The grid covers 0.05–6 s. Signed errors are 100 × (record PSA / target PSA − 1) at saved ordinates inside each band, with no interpolation or tolerance assigned. Across eight pairs, Hector Mine B reaches −13.06% at 0.18911 s and Kobe A reaches +40.29% at 3.15208 s. Among the three pairs represented by the completed windows, the nonlinear-initial union spans −11.75% for Loma Prieta B at 0.21669 s to +36.45% for Gorkha B at 4.34885 s. These figures describe the full matched inputs. The short P36 response intervals have their own limitations.

**Application.** All 42 saved windows show simultaneous horizontal commands, both assignments across the three pairs, 2.5% model damping, a 0.0025 s step, and an additional multiplier of 1.0 applied to previously matched g records with 9.81 m/s² per g. That unit conversion does not verify the original 0.33–3 scaling factors or lower-of-pair selection. The step meets available record, global period, Tn and 0.01 s bounds. The saved nonlinear audit leaves directional translational T1 verification open.

**Release conditions.** Confirm the original scale and matching logs, event hazard compatibility, Gorkha processing history and Loma Prieta endpoint treatment (39.975 versus 39.980 s). Verify the final model's modal range and directional step requirements, then review the actual matched curves against the corresponding target. Retain both assignments. A three-pair response set requires maximum evaluation under §9.3.3. An eight-pair set uses the average. Forty-two short windows do not establish either full-record result.

Periods.csv gives 42 axis and model combinations. Motion.csv gives each component's residuals across the union of each family. Repeated window counts across components and model families refer to the same P36 archives. Run `python ../outputs/Study39/Spectrum/spectrum.py` from the repository root to verify the saved files without launching analysis.
