# material_catalog.py — source documentation

**Python source:** [components/validation/material_catalog.py](../../../../components/validation/material_catalog.py)
**Git baseline content SHA:** 4bf27d83eeff5a7b61e73d97d9ca7c7b40cf88d1
**Subsystem:** Code criteria, benchmark comparison and experimental evidence
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the validation implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R04 R05 R10 R12 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-29 — Stage 04 worker recovery

The literature catalog's native-run worker previously let subprocess launch and run-log write exceptions escape before scheduling the UI completion callback. This left the busy flag true and the Run button disabled. Catch the worker exception, retain its type/message and output path, and schedule the existing window's failure-state update on the UI thread; reenable the Run button and give an explicit retry instruction. The existing process exit path and selected-card/native command are unchanged. Local test-first replay of the exact nested run callback (controlled UI/worker boundary, actual subprocess launch and log I/O): missing interpreter and directory-as-log reproduced stuck Running state; ordinary nonzero exit recovered. After the correction all three cases restored the Run controls, reported FAILED and had no escaped exception; extracted callback compilation passed. Production regression pending CI. This is not a native solver or rendered Windows GUI test. Other remaining GUI lifecycle issues (window closed during execution, thread startup failure, display failure) are outside this patch.

## 2026-11-29 — result image display recovery

The material setup display callback destroyed the prior graph before loading response.png. Real missing and malformed PNG files reproduced uncaught errors and loss of the prior graph. Decode/resize/create the image before replacing prior widgets, close the image file, and return an explicit boolean result. On image preparation failure, report RESULT DISPLAY FAILED, include the attempted and previous output paths, preserve the prior graph and latest displayed path. The catalog completion callback now consumes that result and distinguishes subprocess failure from viewer failure rather than claiming completion first. Actual isolated Python execution of exact retrieved callbacks with real PNG files, controlled Tk boundary and simulated viewer return: display 1/3 before, 3/3 after; catalog 1/2 before, 2/2 after; extracted callbacks compiled. Full production regression pending CI. No native structural run, report provenance acceptance or rendered Tk validation is implied. Widget construction/packing errors after image preparation, busy-state race and closed-window lifecycle are separate remaining issues.

## 2026-12-04 — Stage 30 FVD provenance metadata

The two active FVD cards (published example and nominal research profile) mislabeled `K_kN_m` as metres. Corrected the source metadata to `kN/m` without changing any parameter, source, approval flag, native command or model assignment. The existing generated JSON field guides now carry the new SHA-256 and byte counts; frozen historical inventories and saved project/validation copies remain unchanged. Regression checks both cards' units and numerical values and the shared conversion. No actual device calibration or native qualification is inferred.


## 2026-12-05 — Module 07 exact command and provenance integrity

The catalog contains 17 indexed reference profiles across eight formulations at the reviewed baseline. The native coupon driver and material command exporter now share one effective-wall resolver: top-level steel yield/modulus and concrete strength override nested card fields exactly as before. The table displays those effective values without mutating the original source card. Wall steel cR1 maps to the existing steel_cR1 metadata, not the generic PEER card citation; other nested fields without explicit field metadata are marked as card-level only. FSAM nu is distinct from element Poisson nu. Changed values whose stored metadata no longer matches are flagged, not attributed as exact source values. No paper was newly read or reclassified and no catalog parameter was changed. Export validates before creating a fresh directory and refuses existing bundle directories; a disk failure can still leave an incomplete new bundle. The GUI recovers a failed thread start. Tests cover the indexed cards, actual effective values, command compilation, invalid inputs and refusal to overwrite. Full transitive review, native project calibration, actual GUI and elapsed-time benchmark remain open.
