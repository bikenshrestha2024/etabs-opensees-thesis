# FVD / BRB evidence intake — 2026-12-02

Additive to [source register](../00_RESEARCH_REFERENCES.md) and [master index](../../LITERATURE/MASTER_LITERATURE_INDEX.csv); use stable IDs L010, L012, L050–L058. Eleven uploads represent eight unique works: the second copies of Korkmaz–Kirçil, İnam–Dindar and Guerrero Bobadilla et al. are byte-identical SHA-256 duplicates. Earlier Lin, Yang and Saxena papers were retrieved from the library. Existing references are retained; this is not an exhaustive re-read of every historic upload. No PDFs redistributed.

| ID | Source, year, title and DOI/report | Thesis use and transfer restriction |
|---|---|---|
| L010 / R05 | Şenol Korkmaz; Murat Serdar Kirçil (2026), A Procedure for the Estimation of the Supplemental Damping for Design and Retrofit of RC Buildings with FVDs, [DOI](https://doi.org/10.3390/buildings16040711), §3, Eq. 5, Table 4 | Maxwell series spring/dashpot, supplemental damping design. Actual stiffness, coefficient and placement required; do not double-count explicit and equivalent damping. |
| L012 / R07 | Héctor Guerrero Bobadilla; Rodrigo E. Alva Bañuelos; Luis Iván Velasco Enriquez; Amador Terán Gilmore; Danny Arroyo Espinoza; Javer Humberto Vargas Ortiz; Edgar Tapia Hernández (2025), Cumulative ductility and fatigue life of Buckling-Restrained Braces under severe seismic loading conditions: An experimental study, [DOI](https://doi.org/10.1016/j.soildyn.2025.109700), Eq. 5, PDF pp. 5, 10–11 | Six specimens; mean yield force 204 kN and yield displacement 3.1 mm are experimental benchmark values only. Normalized work and fatigue; peak ductility 13.9 is not a project capacity. |
| L050 | İlhan Emre İnam; Ahmet Anıl Dindar (2025), Deformation and Energy-Based Comparison of Outrigger Locations in RC and BRB-Core Tall Buildings Under Repetitive Earthquakes, [DOI](https://doi.org/10.3390/buildings15193563), §2 and §5.2 Eqs. 2–4 | Sequential motions, peak interstory drift and Park–Ang damage index. ETABS 1G/3G hardening factors 1.31/1.38 are specimen-specific, not Steel02 b. Paper beta 0.05 is not a universal constant. |
| L051 | Dimajo Hope; Mohit Bhandari; Balwinder Lallotra (2025 online), Nonlinear seismic response of damped-outrigger high-rise buildings using static pushover analysis, [DOI](https://doi.org/10.1007/s42107-025-01607-1), PDF pp. 5, 7, 9 | Pushover configuration sensitivity; cannot validate velocity-dependent FVD response. Reconcile coefficient units before using alpha 0.3. |
| L052 | Ali Kaveh; Pooya Zakian (2014), Optimal Seismic Design of Reinforced Concrete Shear Wall-Frame Structures, [DOI](https://doi.org/10.1007/s12205-014-0640-x), §2 and optimization formulation | Constrained discrete structural cost optimization; background, not device constitutive model or NBC substitute. |
| L053 | Patxi Uriz; Stephen A. Mahin (2008), Toward Earthquake-Resistant Design of Concentrically Braced Steel-Frame Structures, [PEER 2008/08](https://peer.berkeley.edu/publications/2008-08), Ch. 5 Eq. 5.5 | Coffin–Manson fatigue framework; no DOI established. Conventional HSS fatigue constants are not BRB core constants. |
| L054 | Mario Aguaguiña; Ying Zhou; Yun Zhou (2019), Loading protocols for qualification testing of BRBs considering global performance requirements, [DOI](https://doi.org/10.1016/j.engstruct.2019.03.094), p. 448 and Table 6 | Steel02 + Fatigue wrapper, 35 specimen calibrations, yielding-length truss assumption and GLP sequences. Fatigue constants require specimen evidence. |
| L055 | Mario Aguaguiña; Ying Zhou; Yun Zhou (2020), Data supporting the development of loading protocols for seismic qualification of BRBs considering global performance requirements, [DOI](https://doi.org/10.1016/j.dib.2019.104803), Tables 2, 4 and §2.3 | Core geometry and strain dataset; exact GLP cycles. |
| L056 | Pao-Chun Lin; Toru Takeuchi; Ryota Matsui (2018), Seismic performance evaluation of single damped-outrigger system incorporating buckling-restrained braces, [DOI](https://doi.org/10.1002/eqe.3072) | BRB stiffness, yield force and elevation sensitivity. Verify transfer in asymmetric 3D model. |
| L057 | Yue Yang; Xin Zhao; Weixing Shi; Jiayue Li (2021), Optimal Design of Mega-Frame Core Wall Structures Equipped with Viscous Damped Outriggers for Human Comfort Performance under Wind Loading, [DOI](https://doi.org/10.1155/2021/6673682) | Alpha 0.3 and wind-based optimization, not seismic calibration. |
| L058 | Ritik Saxena; S. P. Singh; M. Abdul Akbar (2022), Determination of optimum design parameters of non-linear damped outrigger system for high-rise buildings, [DOI](https://doi.org/10.1007/s42107-022-00507-y) | Nonlinear damper optimization sensitivity, not universal properties. |

## Implemented diagnostics

[Device functions](../../components/sections/devices.py) extend the existing factories:
- brb_glp_turning_points: L054 Table 6 and L055 Table 4, GLP-1 (YLR 0.50) 3 cycles at yield, 3 at 1%, then 2 each at 1.8%, 2.4%, 3%, 4%; GLP-2 (YLR 0.60) 3 at yield, 3 at 0.8%, then 2 each at 1.5%, 2%, 2.5%, 3.3%. Use actual yielding length, not full span; displacement-controlled quasi-static turning points only, not time series.
- maxwell_fvd_energy_balance: gap-free series Maxwell, dashpot power abs(F)*(abs(F)/Cd)^(1/alpha), spring stored energy F^2/(2K). Signed end work minus dashpot dissipation minus stored-energy change is the numerical residual. Verify force sign, timestep and gap-free model independently.
- brb_normalized_work: signed integral F du divided by Py*uy; distinct from absolute plastic travel divided by uy. Recoverable energy may remain in open paths. No automatic absolute-value correction or fatigue verdict.
- park_ang_component_index: explicit maximum/ultimate deformation, yield strength, hysteretic energy and beta. Do not treat FVD heat as RC/BRB hysteretic damage.

## Transfer gates

Preserve M0–M6, use separately labeled BRB and combined-device variants. Preserve 32 physical supports, full gravity and NBC Table 5-1 seismic mass distinction. Check axes, connection and elastic transition compliance, yielding length, core area, device force/stroke/velocity capacities. Convert Cd from kN(s/mm)^alpha to kN(s/m)^alpha once. Keep explicit damping separate from inherent damping. Preserve state across mainshock/aftershock with documented inter-event gap. Compare peak/residual drift, torsion, acceleration, shear, axial demand, device heat and plastic demand using identical records. NBC acceptance is distinct from Park–Ang research DI.

No new fatigue defaults, GUI/builder mapping, native device benchmarks or full NLTHA acceptance are claimed. Regenerate existing literature-code audit before claiming complete repository-wide mapping.


## Follow-up implementation and acceptance

### Recomputed private-input identity

11 files, eight unique byte sequences, three duplicate pairs. Local SHA-256 values by stable literature ID (no PDFs committed):

| ID | SHA-256 |
|---|---|
| L010 | 80c6c278e11f68c475a8c428ab34473996692cf6e5489d86b962af59633f62c0 |
| L012 | 719149fbc3af84461156d4b53b7ef2ff2933652de8257436a9a170e479d05f20 |
| L050 | cf497a5fc451b8cd4e89942d837b91a7e7e1c39f22f0db1ae4806303067efa08 |
| L051 | 0c637c51fbd3e74bd7eb155046cf445aacb662418d31096c13481a6445f1a711 |
| L052 | 1b696609488b90175c94270a87dffabdd7133604aa9c22074b1c470ce1466ec0 |
| L053 | 0e183d161f42d370ea64b8c85e5d7e21c736df43dc492855edd0472f98b24ed1 |
| L054 | 64393f927151e3f18f278f5e72b74db328c9c3f6fb9c8ce4180b2553a5f613a8 |
| L055 | 5f95274d95913d2533efd62feaa317f77dee226ae7bb57caab6e6acfc6e14a25 |

GLP schedules checked directly against L054 Table 6 and L055 Table 4. See also the separately maintained [literature catalog](../../LITERATURE/DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md) and existing [native law evidence](../nbc105/STATUS_REGISTER_20261201.md). The latter records earlier native checks with illustrative parameters, not experimental reproduction and not a rerun of this revision.

### New implementations

- `define_brb_fatigue_material` in `components/sections/devices.py`: explicit distinct positive material tags, fatigue E0 (dimensionless strain parameter, not elastic modulus), negative exponent m, finite signed strain bounds, citation and verified yielding-segment declaration. Calls OpenSees Fatigue around an existing Steel02 tag. Steel02 a1/a2 control compressive isotropic hardening, a3/a4 tensile isotropic hardening; these are not independent initial yield stresses. [OpenSees Fatigue](https://opensees.berkeley.edu/wiki/index.php/Fatigue_Material), [Steel02](https://openseespydoc.readthedocs.io/en/latest/src/steel02.html), L053/L054. No automatic building activation or defaults.
- `fvd_harmonic_energy_coefficient`: integrate the L010 Eq. 5 dashpot power over a prescribed sinusoidal dashpot displacement, giving E/Cd = A^(alpha+1) * omega^alpha * 2 sqrt(pi) Gamma((alpha+2)/2)/Gamma((alpha+3)/2). The linear limit is pi*omega*A^2. `size_fvd_harmonic_coefficient` inverts this for common Cd using target cycle energy 4*pi*xi*peak modal energy and multiple actual dashpot amplitudes. This is a derived screening method, not a reproduction of the complete Korkmaz-Kircil optimization or a finite-K response prediction.
- Accepted-step summaries in `components/nonlinear_time_history/device_recording.py` include signed displacement work, model-implied Maxwell heat/storage/residual, and optional normalized incremental BRB work/ductility when explicit yield force (kN) and yield displacement (m) are in the device assignment. Null values mean no eligible calculation. Original unverified sign and fatigue flags remain. Rejected optional diagnostics carry an error status, preserving accepted solver history. Existing initial-axis projected BRB deformation is not true yielding-core strain; no fatigue life is inferred.
- Both `building_exploratory.py` and `runner_and_gui.py` pass the source-bound active-device catalog to the reporting function. Existing CSV/JSON output locations remain. No solver timestep, load, damping region or support definition changed.
- Nine analytical/mock regression methods are now in `tests/test_device_literature_diagnostics.py` (five original, four new). Test command: `python -m pytest tests/test_device_literature_diagnostics.py tests/verify_device_recording.py tests/test_native_device_laws_20261201.py -v`. Source checks are not execution. No native OpenSeesPy installed in this session; repository cannot be cloned from the available container. Connector combined status for prior test commit was empty. Current test/CI results are unverified.

### Still required before final acceptance

1. Exhaustive historical PDF audit (catalog is cumulative, not a full-page inspection of all historic files).
2. Execute current regressions and inspect real CI/native results; prior native tests are historical.
3. Verify yielding core geometry, effective connection compliance, fatigue constants and tag allocation before wiring fatigue into active building overrides; native cyclic GLP reproduction with independent measured loops and calibrated parameters.
4. Full finite-K coupled supplemental-damping optimization over actual 3D configurations, capacity checks and native convergence.
5. Complete genuine full-duration X/Y and Y/X nonlinear cases with actual source exports and current native wall models. First-step wall failure, 768.045 kN gravity discrepancy and native mass/inertia acceptance remain separate open gates. No claim of M0-M6 acceptance.


## Third integration pass — active mapping, finite-K screening and native CI

### Additional historical source checks
- L001 Rob J. Smith and Michael R. Willford (2007), *The damped outrigger concept for tall buildings*, The Structural Design of Tall and Special Buildings 16, 501–517, DOI [10.1002/tal.413](https://doi.org/10.1002/tal.413), §§1.4, 2, 6. Reviewed the earlier uploaded PDF sections. Damper placement needs meaningful relative motion between connected points; inserting a viscous device changes the static/dynamic load path. The 210 m design example and wind-control results are precedent, not a prescribed seismic damping value for the 25-storey building.
- L013/R08 Yongsheng Cao, Yun Zhou, Jiro Takagi, Ke Jiang, Xuesong Deng and Xiaojun Fang (2024), *Experimental and numerical study of buckling-restrained braces configured with out-of-plane eccentricity under cyclic loading*, Earthquake Engineering and Engineering Vibration 23, 957–971, DOI [10.1007/s11803-024-2282-4](https://doi.org/10.1007/s11803-024-2282-4), abstract and §§2.3–3.1. BRB0 and BRB30 compare concentric and 30 mm eccentric specimens; eccentricity changes stiffness, yield, CPD and energy. The axial corotTruss alone cannot represent local buckling, eccentric connection stresses or restraint failure. These remain separate detail checks. No historical duplicate copies are counted as additional publications.
- All eleven current PDF SHA-256 values were rechecked against the earlier recorded table and match. Historical paper review remains partial: metadata searches and selected sections are not a complete page-by-page audit of every prior upload.

### Active BRB assignment (opt-in)
The existing BRB_STEEL02 JSON mapping accepts an optional nested fatigue object. Absent/null or enabled=false retains the previous model; the GUI template defaults to disabled. To activate, provide enabled=true, E0 (fatigue strain parameter), m, strain_min, strain_max, yielding_length_m, citation and yielding_segment_verified=true. Positive a2/a4 required. The builder compares actual 3D nodeCoord chord length in metres with yielding_length_m at rel/abs tolerance 1e-9; the existing truss must span the yielding core itself. Model transition/connection segments separately if they exist. No automatic remeshing, fictitious stiffness, or project default fatigue parameters. Material wrapper tag = 1900000000 + solver element tag (signed-int32 range), reserved for this path; a collision must fail at native material construction. Use actual source and solver tag mapping; do not copy historic saved runtime files over current components.

Native accepted-step recorders add optional core strain and Fatigue damage using eleResponse(tag,"material","strain"/"damage"). Missing channels are null with explicit status. Model response is not experimental qualification; prior projected gravity-incremental deformation and signed work remain separately named.

### Finite-stiffness FVD screening and response-based candidate selection
- maxwell_harmonic_cycle solves a dimensionless periodic Maxwell ODE with SciPy Radau and a bracketed periodic-force initial state. The force scale is Cd*(omega*A)^alpha; the phase equation is dx/dphi = K*A/Fscale*(cos(phi)-sign(x)*abs(x)^(1/alpha)). Work and dashpot heat are independently integrated ODE states. Reports peak sampled force, dashpot stroke and velocity, stored energy change, energy residual, periodic force residual. Inputs describe prescribed *total* axial displacement. This is a component screening tool, not the full building-dependent optimization of L010. Refine the sampling/tolerances before interpreting capacities.
- select_fvd_response_candidates ranks completed candidate matrices by cost, then worst drift, then stable ID. Requires an independently reviewed case-to-motion-SHA256 map and exactly those full-duration cases. Explicit drift, torsion, acceleration and device force/stroke/velocity utilization bounds; rejects missing, duplicate, wrong-fingerprint, incomplete or over-limit cases. Caller-supplied acceptance and fingerprints are not a native solver verification. Full coupled 3D parameter study remains pending; the selector is not an NLTHA runner.
- Added regression tests for the exact linear Maxwell complex-stiffness solution, nonlinear refinement and candidate case/capacity rejection. Native component test uses both GLPs with illustrative core/ fatigue inputs (not a measured calibration), in PR #354.

### Executed evidence (not engineering certification)
GitHub Actions headless pytest on PR #354 first revision 39485b6, Python 3.12.16 / OpenSeesPy 3.8.0.0, run 46804189637, job 143197943961: 2672 passed, 7 skipped, 1828 subtests passed, 1 failure. Only failure was the stale generated literature-code map (tests/test_literature_code_map.py::LiteratureCodeMapTests::test_committed_map_is_current); no native GLP or device diagnostic failures or skips were listed. Four other workflows completed successfully (repository compilation/navigation, integrated tracked-tree review, source discovery, public model disclosure). This is actual native numerical GLP protocol execution with illustrative parameters, not experimental reproduction. The map has been refreshed and PR branch rebased on main with the original native test replayed; confirm CI on the latest SHA separately. New finite-K tests were not part of the first run.
[CI job](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/46804189637/job/143197943961) · [PR #354](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/354).

Full building native NLTHA and experiment validation remain blocked by missing project-specific native ETABS exports and reviewed device geometry/calibration; the local container cannot resolve github.com or import OpenSeesPy. Do not substitute illustrative CI tests for actual measured response, do not lower tolerances, and do not claim NBC compliance. Preserve 32 supports + 44 mesh transfer nodes, full gravity including roof live and NBC Table 5-1 seismic mass distinction, existing M0–M6 and all current source evidence.


### Final CI closure for this integration pass
PR #354 closed without merge when its branch was reset to current main; it was superseded by PR #355. PR #355 head 74eacf5b6fdc496a1ccb53c98d8b85911ef57417 passed all five workflows. Headless pytest run 46805026995, job 143200754329: **2676 passed, 7 skipped, 1828 subtests passed, 15 warnings, zero failures**. The literature-map freshness test passed, and the finite-K Maxwell and native GLP tests were included. Skips: two Plotly-related view tests, two missing-standard-PDF checks, one GUI display test, one Plotly gravity HTML export test, one optional COM bridge test. These are not passes. PR #355 merged into main at 163895f73a6f976d475e680d9ce0c052f90239f1. This evidence is tied to the tested revision; later revisions require their own checks.
[Successful CI job](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/46805026995/job/143200754329) · [Merged PR #355](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/355).

Remaining evidence gates: source-checked historical literature is not exhaustive; native cyclic protocol success with illustrative inputs is not experimental calibration; dedicated display-based GUI checks skipped in headless CI; actual 3D coupled candidate runs, experimental reproduction and complete project NLTHA remain pending. Keep private model/record files local as required in docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md and docs/ground_motions/seismomatch_20261104/RUNBOOK.md.
