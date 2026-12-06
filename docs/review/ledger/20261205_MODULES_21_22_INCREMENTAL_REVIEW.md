# Modules 01–22 — incremental Modules 21 and 22 review

Baseline: `fc6787f90a3028cfc676fd121cfb09e4ff726ca5`, 2026-12-05. Module 20 [PR #471](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/471) merged at this commit after all six candidate workflows succeeded (3,857 tests, 14 skipped, 213 warnings, 2,418 subtests; 141.33 s). Module 19 #469 and earlier package #466 were previously integrated. These results are not fresh tests of this candidate or native engineering approval.

## Module 21

Launcher, complete horizontal-input owner, tests, questionnaire and guides inspected. Relevant Clause 4 helper and downstream building exploratory manifest call inspected; not all of the building solver. Existing 243-state questionnaire regression retained. Corrected raw command-manifest writer's source-overwrite risk using canonical alias guard and atomic JSON. Added production tests for direct/alias output rejection and normal YX mapping. Output JSON formatting may change but no values or solver parameters are altered.

## Module 22

Primary launcher/facades, program/source guides, owner lines 1–188 and relevant canonical Clause 6 and code-basis calculation sections inspected. The 2,417-line GUI owner and all transitive dependencies were not fully read. The existing reader's duplicate headings and extra fields silently discard data; auto-selection previously parsed independently. Shared reader now rejects duplicate headers and wrong-width rows. Existing source/geometry and manual fallback checks retained. Regression covers direct reader, automatic fallback, input preservation and valid fixture. MRSM shares the reader. No change to native computation, adopted Aw/T1, gravity, mass or Clause 6 arithmetic.

## Verification and limitations

Local repository clone unavailable: DNS resolution of github.com failed. Executed isolated transcribed Python replay of the selected reader and command writer with real filesystem/CSV/JSON operations, canonical guard and atomic publication logic, stubbed upstream mapping. Before patch: five failures (duplicate heading, extra field, three overwrite subtests); after patch: five tests passed. This is not full production-import verification. Production test cases added; candidate CI pending. No native ETABS, private model or matching-session evidence available. No speedup benchmark; no physics changes; no weakened gates. Preserved 32 physical supports plus 44 mesh points, full gravity including assigned roof live, separate NBC Table 5-1 seismic mass, two 12m X walls, eight Soil C matched pairs, no rescaling, XY/YX, M0–M6. The 768.045 kN residual, six-component force transfer, native mass/inertia/periods, wall/material qualification, complete NLTHA and native Windows regression remain open. Superpowers debugging instructions accessed; mattpocock skill not available in the accessible catalog.
