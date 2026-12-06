# Modules 01–20 — Module 20 incremental review

Baseline: `8323e45c5f4b5926b45c55765617a4cb855db172` (main), 2026-12-05. Prior [01–18 package](20261205_MODULES_01_18_PACKAGE_REVIEW.md) is preserved. [Module 19 PR #469](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/469) was open and mergeable with 5 successful workflows and the headless pytest workflow in progress at inspection; not merged in this record.

## Scope

Read the numbered Module 20 CLI, paired audit owner, complete existing regression, program/source guides and GUI export callback. Reviewed candidate-factor function and relevant canonical source-output guard, zoning/period helpers; other transitive dependencies and native source models are not fully reviewed. Prior read-first contract preserved; intervening main changes from the prior reviewed baseline were confined to literature inventory files. Scope: GUI output protection, not a change to the spectrum equations, oscillator integration, record scaling, structural physics or acceptance gates.

## Finding and correction

The paired JSON output already refuses destinations that alias either accelerogram, but the GUI CSV export directly opened the selected output for writing. Reuse the existing source-alias guard before computation and immediately before opening the destination. No CSV schema, BOM, numeric values or row count change. The existing writer is still nontransactional; no filesystem lock or blanket protection of unselected inputs is claimed. Two production regression cases added (source overwrite/alias and normal CSV schema). Local clone failed DNS. A manually transcribed callback and real path guard, with simulated UI/timer and placeholder spectral ordinates, reproduced the file overwrite (2 tests, 3 failing subtests) and passed the same two tests after the minimal patch. This is not full production-import or native execution evidence. Full repository candidate tests pending. No speedup claimed.

## Remaining package gates

Preserve 32 physical supports + 44 wall mesh points, full gravity 1D+1L including assigned roof live, separate NBC Table 5-1 mass, two 12 m X walls, original eight matched Soil C pairs (6 near-field / 2 far-field), no additional spectral scaling, XY/YX, M0–M6. EDB/workbook and original matching-session evidence unavailable. Prior Windows failures, 768.045 kN residual, six-component transfer, modal mass/inertia, full Lu cyclic benchmark, materials/devices, first-step wall failure and full native M0–M6 acceptance remain unresolved. Module 20 correction pending production-import verification and CI; no engineering approval.

Editor: ChatGPT GPT-6.2 with GitHub and Superpowers instructions. mattpocock skill not present in available catalog.
