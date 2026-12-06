# Module 23 incremental MRSM review — 2026-12-05

Baseline `fc6787f90a3028cfc676fd121cfb09e4ff726ca5` on main. The cumulative Modules 01–20 scoped software integration was previously merged. Modules 21–22 PR #473 initially reported 8/9 workflows successful, 3,864 passed tests and one failed literature-map freshness test (14 skipped, 213 warnings, 2,424 subtests passed). The lost existing reference marker was restored at `2bb6ee77e72232849c55bc07bce38be58cbbc8db`; separate fresh CI remains required. This branch is independent from PR #473.

## Reviewed scope and correction

Read Module 23 launcher, compatibility facade, program guide, owner lines 1–150 and 282–639, canonical Clause 7 helper, relevant source-guide sections and saved-case tests. Remaining GUI/runner dependencies and native models not exhaustively reviewed. The six-case validator previously accepted an arbitrary positive force multiplier when raw × scale matched the stored scaled shear, even when the scale contradicted the stored ESM reference. It also accepted null required shear/displacement and Boolean response ordinates. Reuse canonical force_scale_factor; retain existing raw-times-scale, state, model, mass and support checks; reject null/Boolean required story values. Add production regression for under/over-scaling, valid reference below or above raw shear, and malformed story values.

## Verification

Direct local Git access failed DNS resolution. Executed a manually transcribed numeric/story validation block with synthetic response values and the existing max(1, ESM/MRSM) arithmetic: baseline six tests, seven failed assertions including subtests; corrected replay six tests passed. This is an isolated Python check, not a production import or native OpenSees run. Production regression added; CI pending. No benchmark or speedup claimed. No new engineering parameters, no weakened missing-mass, modal, gravity or model provenance gates.

## Remaining physical acceptance

Preserve 32 physical foundation joints and 44 wall-mesh transfer nodes; full gravity with applicable assigned roof live, separate NBC Table 5-1 seismic weight; two 12 m X walls and model-matched ULS/SLS periods; existing Soil C records and M0–M6 definitions. Actual source EDB, workbook, native model, modal mass operator, missing-mass correction, CQC/reaction equivalence, six-component cuts, the 768.045 kN residual, first-step nonlinear wall failure and complete NLTHA matrix remain unverified. No approval flags elevated. GitHub and Superpowers verification/TDD instructions used; mattpocock skill not found in available catalog.
