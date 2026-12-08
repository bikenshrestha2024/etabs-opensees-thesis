# soil_c_nltha_suite.py — detailed per-module documentation

**Source code:** [soil_c_nltha_suite.py](../../../../components/nonlinear_time_history/soil_c_nltha_suite.py)

**Role:** Strict read-only eight-pair Soil C source preflight and independent XY/YX/ULS setup. **Does not run the OpenSees model** or approve the ETABS geometry/materials; source input validation is independent of calibrated nonlinear model acceptance.

**Inputs:** Local matched-source directory, registered 16 source filenames + exact SHA-256, dt, PGA and end time in `matched_component_register.csv`. Optional current independently validated modal periods `t1_x_s,t1_y_s,tn90_x_s,tn90_y_s` and proposed analysis dt. `verify_runner_pair` binds a particular X/Y pair to the source register and requires explicit Gorkha/Loma review flags.

**Parameters:** Soil `C`, RC dual wall system `R_mu=3.5,Omega_u=1.4,Z=.35,I=1.0` from the user workbook/code target. Soil C `Ta=.1,Tc=1,Td=4,alpha=2.5`, fitting period `[.05,6]s`, input unit `g`, additional spectral factor `1.0`, conversion to `m/s²` `9.81`.

**Functions:**
- `register_rows`: strict CSV quoting, exactly sixteen manifest rows, unique A/B keys, and validation of paths and digests.
- `audit_suite`: requires each source to resolve directly within the selected matched directory before checking its hash and metadata. Audits eight pair identities and timing, with an optional modal dt/period screen. Missing modal inputs remain **UNKNOWN**.
- `verify_runner_pair`: maps exact SHA-256 values to the selected A/B pair. Gorkha requires the Boolean `True` and a nonblank reviewer name. The shared review message points to the full 0.005 s CESMD-derived records and the 322.940 s matched pair. [Source review](../../../validation/20261207_STOREY3_NLTHA_SHORT_EARTHQUAKES.md#gorkha-and-loma-prieta-source-review)
- `reconcile_loma_runtime_pair`: strictly one zero sample **only in the shorter runtime array** when opted-in with reviewer; does not alter original waveform file.
- `write_suite_report` exports the JSON evidence and rejects destinations that identify the canonical register, a supplied custom register, or a registered waveform, including aliases.

**Output/exit:** `29_SOIL_C_NLTHA_PREFLIGHT.py` writes JSON for all eight pairs; exit code `2` if files do not match and `3` if timing, processing provenance or the supplied modal screen requires review. The existing exploratory runner writes `Soil_C_Matched_Source_Gate.json` for one case.

**Code clauses:** NBC 105:2025 §§4.1, 4.3, 9.3.1–9.3.3 and Table 5-2. The source files are not sufficient to approve the original SeismoMatch initial 0.33–3 factors nor lower common scale: require session logs. See [full Stage 35 guide](../../../programs/35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md).

**Tests:** `tests/verify_soil_c_nltha_suite.py` (stdlib synthetic source checks, source hash, date/event, period-window, endpoint policy). GitHub CI executes these checks but does NOT simulate nonlinear building response.

## 2026-11-29 — full-record timing tied to source waveforms

The production Stage 38 Soil C path now obtains timing from the strict existing SeismoMatch waveform parser and register, derives the runtime duration from sample count and digitization (including only the existing reviewed one-sample Loma endpoint policy), and passes that source evidence to the independent XY/YX saved-result screen. Both cases must reach the verified duration, match the applied digitization, and preserve original waveform hashes through the end of the run. The optional standalone metadata-only verifier remains limited when no source_pair is supplied. Non-Soil-C paths are not newly source-timing-verified by this patch. Local replay of the retrieved prior numeric conditions accepted a 0.01 s example despite the registered Kobe endpoint of 40.940 s; new timing guard rejected shortened duration and inconsistent digitization, accepted matching values. This was an isolated boundary test, not a native run. Actual waveform checks and full-function regressions on synthetic temporary inputs are submitted to CI. No waveform, physical model, damping, convergence or engineering acceptance setting changed.

## 2026-12-04 scoped Stage 35 review

Baseline `45c6b82a29e857a4993b7602a190848c44dc9133`. Launcher, complete suite, strict waveform checker, all existing suite tests and canonical 16-row register inspected; relevant downstream Stage 36/38 calls, shared output/digest helpers, NBC helper functions, JSON schema and code-purpose guides traced. Added validation of register headers, unique case-insensitive filenames and digests, finite nonnegative metadata and strictly positive dt/end time. Normalized digest text; initial runner selection uses the shared streaming helper while the exact parsed-byte validation stays unchanged. Blank endpoint reviewer names fail closed. Optional modal screening conservatively uses both component sample intervals. Explicit Gorkha processing and failed modal screens cause CLI review exit 3, after source failure exit 2. Existing source-and-pair synchronization flag remains limited to those checks. Atomic JSON publication replaces direct writes; source overwrite protection remains. Four regression methods added, including CLI status checks. No new native run, physical approval or measured speedup; concurrent source mutation remains outside this preflight's guarantees. Existing references are retained, including the [shared hashing guide](../shared/file_hashing.py.md), [output contract](../inputs/output_contract.py.md) and [Python CSV documentation](https://docs.python.org/3.12/library/csv.html). No new code clause interpretation or waveform adjustment.

## 2026-12-05 — fail-fast optional modal input validation (Module 29)

After checking the register and matched directory, validate completeness and finite positive numeric values of the five optional modal/time-step inputs before parsing any waveform. Reject Boolean values and normalize invalid conversion/overflow using the existing NBC positive-value helper. This avoids scanning 16 source files for malformed requests; valid numerical strings, omitted modal evidence, canonical period-window/time-step calculations, source hashing, timing and approval flags remain unchanged. Input-validation order changes for malformed requests only. No measured wall-clock speedup or native source verification is claimed. Regression: `tests/verify_soil_c_nltha_suite.py`.
