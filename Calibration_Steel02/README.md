# V154 material calibration work - experimental Steel02 foundation

This is a calibration add-on, not a replacement building model or whole-building approval. Full V153 application remains unchanged.

01_CALIBRATE_STEEL02.py reproduces bounded deterministic calibration using actual SimCenter qfem-0019 stress/strain files (342 samples). Seven parameters are fitted; R0=20,a2=a4=1,sigInit=0 follow the example. Two initial guesses are used. All strain samples are propagated in order; first256 stress samples enter the objective, final86 are withheld. The tail is from the SAME specimen and depends on its prior loading, not independent specimen validation or Bayesian uncertainty quantification. Data source Git blob SHAs and URLs are retained. No acceptance tolerance has been invented.

Training RMSE 26.247 MPa; withheld-tail RMSE32.272MPa; full-history RMSE27.885MPa. Inspect maximum errors too: optimizer convergence is not material acceptance. This coupon is not automatically Fe415, Fe500 or Fe550.

Results include parameter JSON, measured/predicted/residual CSV, four-panel PNG, native material curve, Excel export with unit-conversion formulas and cyclic chart, plus GIF playback. Application card protocol_csv is an absolute generated path; if moved, update it to results/protocol.csv in your extracted folder before using the card in the V152 grade-card editor. All stress values are MPa; multiply by1000 once for kN/m2.

Concrete01 cover card records Terzic Table4 and Base0 measured fc37.8MPa, but cylinder-calibrated E is missing, so peak strain is not fabricated. Confined-core properties require actual transverse reinforcement. See Material_Register.json for source scope and unresolved FVD/BRB/SFI evidence. Neither this add-on nor the papers supplies validated universal nominal-grade cards.

References: SimCenter https://nheri-simcenter.github.io/quoFEM-Documentation/common/user_manual/examples/desktop/qfem-0019/README.html ; multiple-coupon extension qfem-0028; Terzic-Stojadinovic doi10.1061/(ASCE)BE.1943-5592.0000702; Mander observed behaviour doi10.1061/(ASCE)0733-9445(1988)114:8(1827). Source paper review is in the V152/V153 full bundle. Test grade, geometry and boundary applicability before project transfer.

## 2026-11-29 — source-bound calibration inputs

Before running the native optimizer, `load_coupon` checks all three bundled input Git blob fingerprints against the existing provenance register; Windows CRLF checkout conversion is permitted only when normalization reconstructs the declared blob. Both numerical histories must contain exactly 342 finite samples, parsed in their original order. The report uses the same verified provenance snapshot rather than re-reading it after optimization. The native import is deferred until prediction so the data boundary can be tested without an OpenSees runtime. This is source identity verification against the existing register, not independent authentication of that register or experimental acceptance. The 256/86 split, optimizer and material parameters are unchanged. Local extracted-function checks passed; full-module tests on actual bundled data are submitted to CI. No new physical calibration is claimed.


## 2026-12-05 — Module 08 integrity and causal training optimization

The original 342-point source, 256/86 split, seven fitted variables, four fixed variables, bounds, two starts, scaling and convergence tolerances are unchanged. Evaluate only the causal 256-strain training prefix at each objective evaluation; perform a fresh 342-strain replay after selecting the lowest-cost successful finite fit. A native regression compares exact fitted parameters and full response against a retained full-history objective on the actual coupon; an opt-in paired benchmark measures native strain-step counts and elapsed time. Both require fresh CI. Optimizer success alone is not specimen or project acceptance; both starts are recorded. Nonfinite responses and invalid metric inputs fail explicitly; the native domain is wiped even on exception. The CLI defaults to a new results_runs/Run_* location, never the historical results directory. An explicit output may contain only the GUI-owned log; an exclusive reservation prevents accidental reuse. The final report is published only after the plot, CSV, application card and native curve export succeed. I/O failure may leave partial files and a reservation; do not reuse that folder. The old FILE_HASHES.json is retained as historical evidence, not a current code hash manifest. Existing bundled outputs, material cards and project configuration are untouched. Source basis: [SimCenter qfem-0019](https://nheri-simcenter.github.io/quoFEM-Documentation/common/user_manual/examples/desktop/qfem-0019/README.html), sections 5.10.2 and 5.10.5; [Steel02 command](https://openseespydoc.readthedocs.io/en/stable/src/steel02.html). The repository's deterministic split and two-start solver are not a claim of reproducing the original Bayesian inference.


### Modules 01–09 integrated output ownership

The new default for standalone calibration is `09_SOFTWARE_DIAGNOSTICS/RUNS/MATERIAL_LAB/steel02_calibration/Run_*` at the repository root. The integrated GUI uses the selected export owner instead. Earlier `results` and `results_runs` remain historical/readable. Explicit fresh output directories remain supported. Shared reservation is in components/inputs/output_contract.py.

### Verified completion reports

New runs publish the completion JSON after hashing the measured/predicted
comparison, plot, ordered strain protocol, application card and four native
curve exports. The workbench checks those eight SHA-256 values before it
replaces the displayed comparison. It rejects missing or changed registered
files and labels older reports without hashes as legacy. The existing
filenames and numerical acceptance gates still apply. The absolute protocol
path in the application card needs updating if a run is moved and the card
is reused as input.
[Saved result contract](../docs/source/components/validation/steel_calibration_results.py.md)
