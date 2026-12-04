# 2026-12-04 — Stages 36–38 integration checkpoint

Base `c9adc174aae6a4f83534778bebf25ce49ee67024`. Editor OpenAI ChatGPT (GPT-6.2). Scope: integrate the already committed configuration-only Stage 36 and provenance-only Stage 37 fixes; reconcile the shared CI attestation blocker through source inspection, not a gate exemption. Stage 38 native execution changes in PR #410 remain separate and unmerged until its source-matched native requirement is satisfied.

## Reviewed exact sources and tests

| Source | Review | Current blob | Test source blob |
|---|---|---|---|
| `components/model/readiness_dashboard.py::audit` | Entire 330-line file read; audit uses current model binding, project containment, canonical checklist and per-call evidence digest cache. Evidence availability and signed claims are not engineering approval. | `9899bc6c75675709c61b3327da26681bd13e301d` | `c8ebde243b3918a19a47de1332b7bc508e4b17fe` |
| `components/response_spectrum/nbc_pair_spectrum_audit.py::pair_spectrum_audit` | Entire 88-line file read; source existence, distinct paths and bytes, canonical scaling window, finite positive factors, repeated source hash check and lower factor only within accepted range. No spectral/engineering approval inferred. | `0954d0c02970424b3042904105fae1a5a9bc9b80` | `c7abd78b54f211eea367d3dc4af6a65ee540d5d2` |

Both complete test files inspected. The readiness test checks shared evidence is hashed once per audit, missing/external/changed-model and incomplete signoff guards. The pair test checks different-name duplicate content, changed bytes during evaluation, lower factor, out-of-range rejection and input/hard-link output protection. The four source/test blobs above were explicitly matched at main, PR #411 head `8bb0de25d22f15a3f366c6b9d6f668d599136a3b`, and PR #410 head `a30ee46894e82f668183b430e08b282facfa52c1`. The latter's [NLTHA quality CI](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47244281944) actually invokes both targeted scripts and passed. PR #411 [headless CI](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47266542265) actually returned 3143 passed, 7 skipped, 1890 subtests passed. These are software tests, not new native physical validation. The repository validator rejects stale blobs; no change made to that validator.

The readiness cache has request-local snapshot semantics, not protection against concurrent mutation; the spectrum audit's pre/post hashes cannot exclude mutate-and-restore races. These remain limitations. No new scaling rules or engineering values were adopted.

Superseded attestation rows (preserved verbatim; historical provenance remains in the prior ledger and Git history):

```csv
components/model/readiness_dashboard.py,audit,28525a50554ee326622b09ec2714037b12da3307,OpenAI_ChatGPT_20261201,docs/review/ledger/20261201_NATIVE_KOBE_AND_INTEGRATION_REVIEW.md,tests/verify_readiness_dashboard.py,SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED
components/response_spectrum/nbc_pair_spectrum_audit.py,pair_spectrum_audit,4f79f439e71f69885eaa903b700f39a00e14fabd,OpenAI_ChatGPT_20261201,docs/review/ledger/20261201_NATIVE_KOBE_AND_INTEGRATION_REVIEW.md,tests/verify_nbc105_pair_spectrum_audit.py,SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED
```

## Module status and change inventory

| Module | Prior exact head / evidence | Correction | Current gate |
|---|---|---|---|
| 36 | PR #412, original `c703d456c6b1d311ef0344d41959edcb0ab37a54`; follow-up `71f9b9280b42c606083edd27f928f6c9d0a49afa` | Explicit registered waveform bytes, model-map validation, output safety, shared SHA helper, five added regression methods; generated map row synchronized to scanner count (284 lines, 6 tags, 5 internal references, no external source change). | Original headless suite 3143 passed, 1 failed, 7 skipped; failure solely stale generated map, [CI log](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47267668149). Fresh checks required. |
| 37 | PR #411, `8bb0de25d22f15a3f366c6b9d6f668d599136a3b` | Duplicate keys, non-standard constants, unreadable sources, invalid paths; four regression methods; existing guides updated. | Headless passed; integrated audit failed stale attestations; fresh combined CI required. |
| 38 | PR #410, `a30ee46894e82f668183b430e08b282facfa52c1` | Registered bytes and staged model binding, paired completion, near-endpoint trial guard, positional history scan. | 8/9 CI passed, integrated audit failed same stale attestations; native source-matched full building case BLOCKED. Prior detailed [review record](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/52539139540bbae16a62e6580184e991a20ead46/engineering/agent_edits/20261204_STAGE38_EXISTING_NLTHA_REVIEW.md) exists on PR #410 branch. |

Stage 36/37 full launcher, owner and existing tests were inspected in preceding scoped reviews (source guides contain detailed changes and scope). Stage 38 relies on the separately recorded source review and component oscillator witness; no new native run in this turn. The exact source model, actual local SeismoMatch waveforms and current Windows ETABS workbook were not available. Local checkout attempt failed DNS. No private data added. Stage 36/37 report writes are not transactional; do not run against concurrently changing input or output files. Full dependency-chain review and performance benchmarks remain incomplete; no speedup is claimed for Stage 36/37. Stage 38's prior report measures 3.0011 to 2.5999 s median on synthetic saved histories, not native building solve.

## Engineering contracts and acceptance

32 physical supports + 44 wall mesh points, full 1D+1L including applicable roof LL, independent NBC 105:2025 Table 5-1 seismic weight, M0–M6, eight paired events, 112 configs and 224 intended histories are preserved. Configuration generation is not execution; dashboard hash verification is not engineering approval. Gorkha and Loma Prieta review, ULS/SLS input basis, model/modal/material validation, full paired NLTHA, step refinement and code approval remain NOT_VERIFIED. No physics changed in this integration candidate.

Continuation: run exact-head combined CI and review the actual diff before any merge; do not merge Stage 38 physics/execution changes requiring native evidence. Follow the Windows native run sheet and Stage 38 guide on the review branch for check-only, trial, full record and same-source validation. Preserve earlier PRs and native logs.

## Subsequent 2026-12-04 integration checkpoint — Stages 34–38

Base `45c6b82a29e857a4993b7602a190848c44dc9133` (merged PR #413). Editor OpenAI ChatGPT (GPT-6.2). Read-first contract blobs unchanged: AGENTS `0391938c3d8863c2a4da0dbc9aa9b143e78d9ec1`, physical contract `ec30ad076bae339eb8642b4dfb9f5d55940c1475`, skill `14bf581695be10fa743bd7055e175ea946112e5a`. No source model, geometry, support, seismic weight, gravity or solver setting edits in the integration. Source EDB/workbook, actual registered waveforms and site/model-specific evidence UNAVAILABLE. Keep them local.

| Stage | Exact previously tested candidate | Executed CI and numerical witness | Integration scope |
|---|---|---|---|
| 34 | #415 `beec9423c6da6102886689bf26b226fb7cc4de87` | 6/6 workflows; [3152 passed, 7 skipped, 1899 subtests](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47275371356). Default-grid replay 2402/2402 serialized pairs equal; max unrounded difference 1.6653e-16 g; isolated row prep 2.9608 to 2.2663 ms. | Exact 11 files from #415; canonical spectra, factor validation, period grid, strict CSV and plot handoff; [review](../../../engineering/agent_edits/20261204_STAGE34_DUAL_TARGET_REVIEW.md). |
| 35 | #414 `f1ec24b05644e5f43f78b85e46a6f488dee26ca3` | 5/5 workflows; [3152 passed, 7 skipped, 1900 subtests](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47270729547). No runtime benchmark. | Exact 8 files from #414; source registry, hash, timing/provenance/modal gates and atomic report; [review](../../../engineering/agent_edits/20261204_STAGE35_SOIL_C_PREFLIGHT_REVIEW.md). |
| 36 | #412 via #413; current main `45c6b82a29e857a4993b7602a190848c44dc9133` | [Post-merge 3148 passed, 7 skipped, 1890 subtests](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47269609974) (shared with 37). | Already merged. 112 configs, 224 intended histories, not executed. |
| 37 | #411 via #413; current main `45c6b82a29e857a4993b7602a190848c44dc9133` | Same post-merge CI as Stage 36. | Already merged. Evidence status is not engineering acceptance. |
| 38 | #410 `52539139540bbae16a62e6580184e991a20ead46` | 9/9 workflows; [3157 passed, 7 skipped, 1899 subtests](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47269709750); earlier oscillator and synthetic saved-history witnesses only. | Native gate OPEN; separate branch. No full paired source-matched building run established. |

The 34 and 35 path sets are disjoint (11+8). This candidate adopts the exact tested blobs and adds only this cumulative record/link repair. Exact-head combined CI is mandatory before merge. On integration, reconcile #410's sole shared changed path (NLTHA literature-use map) rather than overwrite either row set; verify fresh CI on its combined candidate. Do not merge the native-required execution change solely on software CI. All statuses above are historical exact-head observations, not promises of future results.

**Continuation:** generate separate C/D target files with actual reviewed Z/I; preflight the sixteen original bytes and check modal bounds; prepare seven independently attributed model exports and 112 configs; use Stage 38 check-only and fresh full XY/YX run with actual registered Kobe A/B, correct variant identity and source tags, then verify accepted histories to 40.940 s. Keep first-step diagnostics, all failed cases and actual material/energy/step-refinement evidence. Stage 37 consumes source-bound evidence, not a substitute for native tests. Gorkha duration, Loma endpoint, original SeismoMatch logs, SLS basis, Vs30, 768.045 kN local reactions, floor mass/inertia, rigid-end zones, mesh transfer and full M0–M6 suite remain open. No private evidence uploaded. Full indirect dependency chain and automated Stage 36-to-38 invocation not independently proven.
