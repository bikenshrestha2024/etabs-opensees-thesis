# Historical review plans — current integration crosswalk (2026-12-05)

Baseline `69d54a1296625d64d0b6e6a3be247c5f082a074b`. This is a planning consolidation only, not a new engineering acceptance. Original plans remain immutable at [#168 all-module handoff](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/1885a7a184ebf850db6d8c8d00a2287bc3322ed3/docs/superpowers/plans/2026-11-23-all-module-handoff-verification.md) (blob `cd2b8f69bf1f47b4da9f1a330811a5431aae9f6d`) and [#129 NBC integration](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/e47b0a8747fa7419d0b6bef0c24905c8ad29a4b4/docs/superpowers/plans/2026-11-21-nbc105-multi-agent-clause-integration.md) (blob `9f35b025225e60c7b3c73392f1ec3c44e384e5b8`).

## All-module handoff obligations

| Historical task | Current owner/evidence | Outstanding |
|---|---|---|
| 1 SOURCE_INPUTS | Source workbook/EDB registry and readiness modules 02–05 | Actual current source hashes and workbook recalculation |
| 2 MODEL | Current assembly, source identity and rigid-zone audit | Native topology/offset/mesh force equivalence |
| 3 SECTIONS | Material/device modules 06–15; area archive #486 | Full wall, material, device qualification and source reinforcement |
| 4 GRAVITY | Modules 16–17, #482/#488 and reaction registry | 768.045 kN residual, six-DOF cuts, signed P-Delta transfer |
| 5 MODAL | Module 18 and canonical NBC 4/5 owners | Native floor mass, inertia, modal/Rayleigh equivalence and source review |
| 6 ESM | Module 22; #489 linked source-state guard | Source-hashed X/Y ULS/SLS actual solved responses |
| 7 MRSM | Module 23; #487 source refresh; saved six-case verification | Native modal/generalized mass, missing-mass and response parity |
| 8 LTHA | Module 24; #490 scope labels | Actual full-duration source-matched XY/YX comparison |
| 9 NLTHA | Modules 25–26 and later full-history gates | First-step wall failure, material mapping, actual full histories |
| 10 VALIDATION | Current gravity/response comparison and evidence gates | Independent native acceptance of same-source forces, masses and responses |
| 11 GUI | Main launcher and case-local output contracts; #485/#487/#489 | Complete Windows GUI interaction and all saved-case handoffs |
| 12 SHARED/TOOLING | #491 canonical AST/GUI/reflective candidate audit, workflow registry | Exhaustive semantic review and actual runtime/callback coverage |

## NBC integration obligations

| Historical task | Current status / owner |
|---|---|
| 1 Clause register | Dedicated Clause 1–10 modules and source matrices; independent exhaustive acceptance open |
| 2 Clauses 1–4 | Pure reference rules and selected production callers; actual site and all source provisions need independent review |
| 3 Clause 5 | Current period, grouped Aw, storey-mass and 9.81 constant rules; actual native mass, COM, inertia and Rayleigh parity open |
| 4 Clause 6 | Canonical ESM owner; actual model-matched force and reaction comparison open |
| 5 Clause 7 | Canonical modal scale/CQC reference and report checks; complete missing-mass implementation and native verification open |
| 6 Clause 8 | LTHA history and diagnostic checks; complete source-bound records and response parity open |
| 7 Clause 9 | NLTHA preflight and evidence gates; nonlinear wall and complete histories open |
| 8 Clause 10 | Reference tables and stated interpretation; independent table/figure/footnote and member checks open |
| 9 Integration | Current CI and discovery audit are software evidence, not complete clause or engineering acceptance |

Governing sources: [acceptance register](../../00_THESIS_ACCEPTANCE_GATES.md), [NBC clause index](../../nbc105/README.md), [native Windows run sheet](../../validation/20261204_WINDOWS_NATIVE_RUN_SHEET.md), and [canonical program index](../../programs/00_PROGRAM_INDEX.md). All open requirements remain in these governing registers. No task checkbox is promoted to PASS by this crosswalk.

## Other historical branches

- #373: the current main incorporates substantive shared hashing, history processing and beam-audit changes. Preserve historical [benchmark implementation](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/e6b26ae14a352cfe009c6174e99e63f5831fbf64/tools/benchmark_exact_data_paths.py), [timings and method](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/e6b26ae14a352cfe009c6174e99e63f5831fbf64/docs/review/ledger/20261202_EXACT_DATA_PATH_PERFORMANCE.md), and [history audit measurements](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/e6b26ae14a352cfe009c6174e99e63f5831fbf64/docs/review/ledger/20261202_HISTORY_AUDIT_AND_VIEWER_PERFORMANCE.md) as historical evidence. The benchmark executes a trusted Git revision; no new execution or whole-workflow speed claim. Numeric PDF extraction UTF-8 is reconciled; unverified page/target-specific digest alias and current benchmark compatibility remain open.
- #310: alternative Mumps and primary algorithms remain runtime-specific; do not enable unqualified solver defaults.
- #3: current prepared device recorders exist. Historical FSAM range and additional Tn/10 policy differ from current source; require reviewed scientific and runtime evidence, not blind adoption.
- #14: external Claude marketplace/plugin setup is outside the engineering module scope; no external marketplace installed.

No project EDB, source workbook, original records or private model evidence was uploaded. The 32 physical + 44 mesh-point, full gravity including applicable roof live, and separate NBC Table 5-1 contract remains unchanged.
