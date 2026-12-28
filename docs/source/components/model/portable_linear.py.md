# R90 standalone linear analysis

## Run a layout

Open **Direct OpenSees → M0–M6 ESM / MRSM → Run scripts…** in the main GUI or the checks window beside either linked Studio project. Choose a layout or the sequential queue. Select **All** for full gravity and both limit states. **Gravity** alone solves D + L. **ULS** and **SLS** each run the corresponding static and modal checks. Form edits do not change the frozen inputs. Use **Write .py / .tcl** to export a new, reviewed set. **Python / Tcl models** opens the latest matching pair.

From the export folder, run either command in your activated environment. Substitute M0 through M6.

```powershell
python M6.py --run all
OpenSees.exe M6.tcl --run all
```

The script needs no EDB, ETABS connection, case files, previous responses or repository imports. Use a writable folder. Python uses OpenSeesPy 3.8.0 with PythonSparse, NumPy, SciPy and threadpoolctl. Tcl uses native OpenSees 3.8.0, UmfPack and ARPACK. Both require ASDEmbeddedNodeElement. The GUI uses the current Python interpreter and detects the project's native Tcl distribution under the same environment. Use Python for the full sweep. Native ARPACK on this Windows build is much slower.

Without `--run`, the exported model retains the build-only API, including the reviewed damper links. All linear solves exclude both FVD links and their replaced steel hosts. They give no credit for supplemental damping. No time histories run.

## Check results

Each launch creates a unique adjacent folder. Require `complete.json` or `complete.txt` and check individual values. An interrupted folder is incomplete. Solver completion does not establish design compliance.

* Gravity reactions use 32 physical supports. Each support file contains node tag, Fx, Fy, Fz, Mx, My, Mz in kN and kN m. Static reactions include the applied gravity. Spectrum reactions are positive component envelopes.
* `uls_static.csv` contains 16 signed NBC earthquake rows and eight IS initial rows at each level. `sls_static.csv` contains eight signed service rows per level. The `ecc` field denotes the sign of five percent plan eccentricity. Drift columns are ratios. Lateral displacement subtracts the corresponding gravity-only response. The IS initial sensitivity has no NBC design drift entry.
* `*_modes.csv` contains periods, participation factors and individual effective mass percentages. The six MRSM cases cover X and Y at zero and both accidental eccentricities. Each stories file contains elevation, scaled shear, design displacement and two edge drift ratios. See Python's completion JSON or Tcl's state MRSM CSV for raw and scaled shear, mass and force multiplier.
* Python NPZ files store tags, component counts and concatenated scaled global element end-force envelopes. Split at the cumulative counts. Do not use positive component maxima as simultaneous signed joint actions.
* Tcl saves 40 signed normalized modal rows as native float64 in `*_global_modes.bin`, ordered by the element index and its component counts. For a channel multiply its modal vector by the case gamma vector, combine by 5% CQC and then apply the case force factor. These binary records are unscaled. The six `*_scaled_elements.bin` files contain the resulting scaled envelopes as native float64 in the same element order, one value per component. Tcl also combines the reported support and storey responses.

## Calculation and code boundaries

| Reference | Applied check and scope |
|---|---|
| Nepal DUDBC, NBC 105:2025, Seismic Design of Buildings in Nepal, §3.2.1, p. 17 | The 95 m case uses MRSM for governing linear ULS evaluation. ULS ESM is a comparison and base-shear reference. |
| §3.4, Table 3-1, p. 19 | Replay the retained ULS and SLS stiffness profiles and PDelta transformations. The retained torsion assumption needs compatibility review. This export does not determine stiffness from reinforcement. |
| §§3.6, 4 and 5.2, Table 5-1, p. 30 | Five load patterns. Full D + L and the separate 1.2D + 1.5L static check. Seismic preload uses D + 0.3L. Storey weights exclude fixed masses. Storey 25 is an occupied floor. The site inputs are Soil C, Z 0.35, I 1, Rμ 3.5, Ωu 1.4, Ωs 1.2. No snow, earth pressure, static liquid or §4.3 vertical trigger was declared. |
| §§5.1, 5.5.3, 5.6 and 6, pp. 29–39 | Solve Rayleigh displacements per axis. Cap at 1.25 times the wall-area period. Distribute shear with the period-dependent exponent. Compare first-order and P-Delta edge drifts. Apply Table 6-1 factor 0.85 to ESM and Rμ to ULS displacement. Screen ULS at 2.5% and SLS at 0.6%. |
| §§7.1–7.5, pp. 40–41 | Use 40 modes after seismic gravity, both horizontal participating masses ≥90%, CQC at 5% damping. Stop if a retained frequency reaches 33 Hz pending missing-mass review. Apply max(1, ESM/raw) to force responses only. |
| BIS, IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings, §7.2(d), p. 7 and §§7.3.9–12, p. 8 | Initial P-Delta sensitivity uses 1.2D + 0.5L ± 1.5E with NBC ULS E and both accidental eccentricities. These cases are separate from seismic preload and NBC drift. See the stability screen in the study report. |

### Independent IS checks

IS §6.3.3 Table 4 lists Indian minimum design base-shear coefficients from 0.7 to 2.4 percent for the height band up to 120 m. No Indian zone was assigned to this Nepal site. The minimum observed scaled shear divided by the matched seismic weight exceeds 7 percent. This magnitude comparison does not select an Indian zone or replace the NBC scaling check.

IS §7.2(a)–(c), Tables 5–6 and §§7.3.3–8 require separate attention to joint offsets, diaphragm behaviour, cracked properties and foundation flexibility. The current run retains the NBC profiles, rigid diaphragm assumptions and 32 physical foundations. The wall mesh follows the current geometry and does not add foundation restraints. Independent verification of wall-edge transfer, soil sensitivity and the IS wind branch requires additional evidence.

A complete code review still needs the site investigation and soil classification, system eligibility, torsional and vertical irregularity, diaphragm and wall load paths, stiffness and foundation sensitivity, wind, strength, connections, capacity design and detailing. These scripts do not establish equivalence to an EDB or an approved foundation model. They do not repeat the design workflow's signed MRSM member combinations, Annex B sensitivities or separate IS shear checks. Response-history, device qualification and nonstructural checks remain outside this linear analysis.

## Native Tcl eigenvalues

The retained model has a cluster of close frequencies across mode 40. Asking native ARPACK for exactly 40 stalled on the Windows build. After committing the gravity preload, the script rebuilds the analysis objects with a linear algorithm and the same constraints, RCM numbering and UmfPack. It requests 67 generalized eigenvalues to move the cutoff beyond the cluster. This count is specific to the tested R90 models. A model change requires a new convergence check.

The script validates the count, positivity, finiteness and ordering. It uses only entries 1–40 for the 33 Hz screen, cumulative mass (zero-based index 39), modal forces, CQC, scaling and drift. It retains the original geometry, mass, preload, damping, response mode count and tolerances. The extra modes give no credit toward 90% participation. See [OpenSees ARPACK implementation](https://github.com/OpenSees/OpenSees/blob/master/SRC/system_of_eqn/eigenSOE/ArpackSolver.cpp) and [validation results](../../../../REPORTS/STUDIES/R90/Standalone/README.md).

Use **More tools → M0–M6 member checks** in the linked GUI for the [common reinforcement review](../../../validation/R90_FIXED_SECTIONS.md#recheck-the-common-r90-bars-from-the-gui). This separate operation requires the matching working study and its signed combination recorders.

## Sources

* [DUDBC, NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) and the supplied BIS IS 16700:2023 first revision. Page references use printed numbering.
* OpenSees documentation on [eigen](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/eigen.html), [modal properties](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/modalProperties.html) and [response spectrum analysis](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/responseSpectrumAnalysis.html).

The drift limits come with the other inputs from `DRIFT_LIMITS`, NBC 105:2025 §5.5.3, printed p. 37. The script does not hold its own copy.
