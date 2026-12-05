# Stage 32 scoped review — 2026-12-04

Editor OpenAI ChatGPT (GPT-6.2). Base `b7a0391c06baf9e2ac5a1f6531e4aabb40af2fbf`. Read-first triad unchanged from prior complete reads. 32 physical +44 mesh points, full gravity including applicable roof live separate from NBC Table 5-1 seismic weight, 12 m X-wall policy and solver parameters preserved. Private source data unavailable, no upload.

Complete launcher (30 lines), owner (89), spectrum engine/GUI (379), pair tests (91), Newmark tests and program/source guides read; relevant Clause 4/9 helpers, parser and facades, attestation verifier and prior output writer reviewed. Caller search includes plotting/history spectrum consumers; no exhaustive indirect review. Official DUDBC printed pp.24,46,47 inspected (https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf). Corrected example .45 and 7.2 s upper to illustrative .35, 1.4, 3.5, T1=3. Shared validation, atomic report, direct parser, GUI rejection, synthetic AT2 scalar replay, explicit nonapproval. Newmark arithmetic unchanged. Actual source units, processing, matching, site/model and swapped orientation coverage open. Pre/post digest is not immutable parser snapshot. Tail limit is a software policy. CI pending, no new benchmark.

Prior source attestation invalidated by source edit; preserved here rather than claiming tested status before execution:

```csv
components/response_spectrum/nbc_pair_spectrum_audit.py,pair_spectrum_audit,0954d0c02970424b3042904105fae1a5a9bc9b80,OpenAI_ChatGPT_20261204,docs/review/ledger/20261204_STAGE36_38_INTEGRATION_REVIEW.md,tests/verify_nbc105_pair_spectrum_audit.py,SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED
```

Reissue exact-blob attestation only after observed successful tests. No validator weakening.

## Executed software verification

Initial candidate `a422e5db5434ee24324a84b6f133645af74f0030` had duplicate GUI exception header; corrected in `278808f02dec576e4c17d105cd9940a37957c21f`. Corrected exact head passed six of six workflows, including [headless regression](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47280847332): 3163 passed, 7 skipped, 15 warnings, 2171 subtests passed in 95.94s (0:01:35). Source owner exact Git blob `6ae45257e8f790cf1ad97386dc89002c668df3f3` is reattested SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED only now, after completed tests. Existing historical attestation preserved above. New final documentation/attestation head requires fresh CI. No native source validation. Printed p.23 Eq.4.1(2) also independently inspected, confirming upper 6 s spectrum domain.

## Owner clarification: supplied records already matched to Soil C (2026-12-04)

The registered suite is 8 A/B pairs, matching interval .05–6 s and target factors from the canonical Stage 35 owner. Changed Stage 32 candidate to automatically recognize exact registered hashes (explicit matched-soil-c available); never rescale, report additional factor 1.0 and no original-factor range approval. Distinct raw path retained. Recalculate PSA at as-supplied amplitude and report deviations and both declared axis window coverage; no acceptance tolerance or actual source approval. Header/filename guard prevents apparent matched exports being treated as originals. Strict registry metadata check plus shared record parser and pre/post hashes; no immutable parser snapshot guarantee. Source files unavailable; new synthetic registered-pair regression only, CI pending. Previous exact tested attestation archived below, reissue only after fresh tests.

```csv
components/response_spectrum/nbc_pair_spectrum_audit.py,pair_spectrum_audit,6ae45257e8f790cf1ad97386dc89002c668df3f3,OpenAI_ChatGPT_20261204,docs/review/ledger/20261204_STAGE32_PAIR_SPECTRUM_REVIEW.md,tests/verify_nbc105_pair_spectrum_audit.py,SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED
```

## Filename and field grouping clarification

Owner confirmed all filenames containing Matched denote already-matched records and study grouping six near-field/two far-field. Reuse canonical FIELD_TYPE in the report; case-insensitive filename substring guard, including supplied alias name, is declaration only. Independent distance/source suitability still unverified. Regression adds substring variants and grouping. Previous matched-mode head 0c4a7d0eb86dc82944252fba1d25d64c33b3f1bb: 3163 passed, 1 failed, 7 skipped, 2171 subtests (run 47283536737); NLTHA quality also failed the same missing public helper REF tag (47283536644). Added internal guide reference, no validation bypass. Fresh CI required; no private source files available.

## Confirmed owner-policy software regression

Exact head `e57daf208973ec4b4a14a37843a17206e493fb7c` passed all six CI workflows, including [headless regression](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47284139914): 3165 passed, 7 skipped, 15 warnings, 2174 subtests passed in 72.93 s. The new source blob `6f880446834b02a16543acf422b9bf82bccd1b4f` is reattested after actual test execution. The filename policy, six near-field/two far-field study grouping, registered A/B verification and unit additional scale remain unchanged. No native acceptance or independent field classification asserted. This documentation-only commit requires exact-head CI.

## Exact checked waveform snapshot follow-up

Base `d720f24c0cfb394a94b4e49eaf94c51fbfa7704e`. Read-first blobs unchanged from prior full reviews; 32+44 supports, full gravity versus NBC seismic mass, 12 m wall and matched suite policies unchanged. Full pair audit source inspected, strict matched verifier parse/check/audit and CLI inspected, generic record parser inspected, existing matched waveform and relevant pair tests inspected. Stage 32 previously parsed a registered source twice (strict metadata and generic waveform); now the strict verifier returns its checked samples from the same bytes as the SHA256. The metadata-only public interfaces remain unchanged. Keep pre/post source digests, no interpolation, no scaling, no modified solver; preserve zero-acceleration start. Reject repeated/decreasing times even inside absolute spacing tolerance. Synthetic tests check exact byte/sample binding, one parse read, unchanged metadata, no generic-reader call, strict chronological and zero-start checks. Original-mode binding and native solver path remain unchanged. No actual source records or native model supplied. No benchmark claimed, fresh CI pending. Previous tested attestation preserved, reissue only after test execution:

```csv
components/response_spectrum/nbc_pair_spectrum_audit.py,pair_spectrum_audit,6f880446834b02a16543acf422b9bf82bccd1b4f,OpenAI_ChatGPT_20261204,docs/review/ledger/20261204_STAGE32_PAIR_SPECTRUM_REVIEW.md,tests/verify_nbc105_pair_spectrum_audit.py,SOURCE_INSPECTED_TESTED_NOT_NATIVE_VERIFIED
```

### Executed snapshot regression

Exact head `0bb4355ace33f14899c32cd47dda20943444ab11` passed 6/6 workflows, including [headless regression](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47291041407): 3171 passed, 7 skipped, 15 warnings, 2181 subtests passed in 101.93s (0:01:41). Reattest exact source blob `953eac8c4261354548d6487b2e50709876348561` after actual execution; no native/source record qualification. Documentation-only candidate requires exact-head combined CI.

### Matched header window follow-up

An unregistered, neutrally named export can place the SeismoMatch signature after the initial read prefix by starting with a long comment. The original-record gate now checks the strict matched verifier's eight-line signature window when the prefix cannot cover it. The regression first confirmed that the canonical matched parser accepted such a sample, then required the original-record scale fitter to reject it. The existing paired-spectra and plotting regression set passed 94 tests and 234 subtests with the Stage 32 and Stage 34 changes. This check does not attest to private waveforms, original SeismoMatch scale logs or site/modal provenance.
