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


## 2026-12-05 — independent catalog verification follow-up

PR #443 was merged as `16dab0ef8257fed89923d71ba9c7ced8b3a19036`; 5/5 pre-merge and 7/7 post-merge workflows passed (3723 tests, 2364 subtests, 10 skipped, 213 warnings). The follow-up exercises the actual indexed cards, not reconstructed examples: an isolated child process executes each exported Python material definition on the installed OpenSeesPy build. For uniaxial/idealized BRB cards, short ordered coupon stress is compared to the Module 06 driver with the existing MPa-to-kN/m² and core area/length conversions. FVD and FSAM are definition-only checks, not device or wall response reproduction. Fresh CI evidence is required.

The opt-in benchmark loads the exact previous command implementation from Git `687b3c3dc547cdb048135d3259f1cb4de88b34b6` and compares its duplicate calls, current validated duplicate calls and current validated single-call reuse on every indexed card. Nine alternating-order repetitions; exact command text and immutable inputs required. Separate Python allocation peaks are measured. Timing is not a pass threshold or a solver benchmark.

### Targeted primary-source documentation recheck

Accessed 2026-12-05 (specific sections only, not a full-paper reread):

- [SteelMPF command](https://openseespydoc.readthedocs.io/en/stable/src/SteelMPF.html): recommended R0=20, cR1=0.925 and either cR2=0.15 or 0.0015. Keep the printed appendix 18.5 separate, not a silently substituted calibration.
- [ViscousDamper example 1](https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material): example K=300 kN/mm, Cd=280.3 kN(s/mm)^0.3, exponent 0.30; 12/24/36 mm, 0.5 Hz history. This is not building damper sizing.
- [E-SFI author input documentation](https://kkolozvari.github.io/E-SFI-MVLEM-3D/): CoR=0.4, ThickMod=0.63 and out-of-plane Poisson=0.25 are distinct element defaults.
- [FSAM command](https://openseespydoc.readthedocs.io/en/latest/src/FSAM.html): friction nu and dowel alfadow are different from plate Poisson ratio; documented open ranges (0,1.5) and (0,0.05). Existing profiles satisfy these ranges; do not generalize to approval of arbitrary edited cards.
- [SimCenter qfem-0019](https://nheri-simcenter.github.io/quoFEM-Documentation/common/user_manual/examples/desktop/qfem-0019/README.html), sections 5.10.2 and 5.10.5: 342 ordered observations, seven estimated Steel02 parameters, four fixed parameters, distinct Bayesian and deterministic routes. This confirms the problem definition, not the exact repository-specific fitted result or independent validation.

No new original paper read-in-full status, parameter values or source purity approvals are recorded. All remaining full-publication and project-native acceptance gates stay open.

## Catalog bundle publication

`export_bundle` reserves a fresh, unlinked output directory and stages the four established artifacts under short temporary filenames for long Windows export paths. The shared writer publishes `BUNDLE_MANIFEST.json` last with the profile, formulation and exact SHA-256 of all four files. A staging failure leaves no published files. A publication failure can retain individual files for diagnosis without a completion manifest. The manifest records export status only. The native component study and existing saved result readers keep their established paths. [Catalog guide](../../../../Material_Catalog/README.md)


### Native failure and source-convention correction

CI 47472475178 failed on the raw PEER_Web_SteelMPF card (3723 passed, 11 skipped, 2364 subtests passed; one failure). The first 15 indexed cards passed their assigned checks; the last wall card was not reached. PEER 2015/12 Fig. 2.22 defines R = R0 - a1*xi/(a2+xi); the current OpenSees SteelMPF convention uses R0*(1-cR1*xi/(cR2+xi)). The original 18.5 value is retained verbatim in the archived card and source_native_values. The shared study-card resolver converts the recognized printed a1=18.5, R0=20 to cR1=0.925 for native commands, coupon studies and provenance rows, preserving cR2=0.0015. Unknown or edited cR1>1 conventions are refused, not guessed. The study report contains effective inputs and the original source-native data. This agrees with the existing single-source research building path; no building assignment or diagnostic transition mode is changed. The benchmark now requires exact legacy command equivalence for 16 cards and exactly one identified conversion for the PEER steel card. Native recheck required.

Correction to the earlier source-discrepancy report: the primary report text, Appendix B.3 (printed p.90, PDF index 102; extracted lines 3297–3320, especially line 3307), explicitly states xcrp=10000 for both web and confined concrete. Appendix A, printed p.74, also identifies 10000 as an example tension-stiffening value. The previously reported 100000 was an erroneous reading and is withdrawn. Both PEER_Web_ConcreteCM and PEER_Web_ESFI_Patch agree with the printed xcrp value; their provenance rows record the specific locator and distinguish edited values. No numerical card or production material assignment is changed. This is a targeted parameter recheck, not complete specimen reproduction. [Primary report](https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf); [native SteelMPF source](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/uniaxial/SteelMPF.cpp); [command docs](https://openseespydoc.readthedocs.io/en/stable/src/SteelMPF.html). PDF screenshot failed, text-layer inspection only.
