# 2026-12-05 private Markdown intake reconciliation

Baseline: `16dab0ef8257fed89923d71ba9c7ced8b3a19036`. The user supplied 19 Markdown exports (18 article/report files and one appendix), not the original PDF images. The 18 page-labelled files contain 523 page headings in total. These are file inventory and selected evidence checks, not a full semantic reread or native validation. No uploaded full text, figures, or proprietary model data is redistributed.

## Intake-to-canonical crosswalk

The numeric count is the number of baseline generated VERIFIED_SOURCE_VALUES.csv rows referencing the canonical source (not a count of newly adopted values; separate tables, formulas and documentation are not counted). All SHA-256 values below are for the **Markdown export**, not the original PDF. Existing source IDs and generated registries remain authoritative.

| Supplied ID / filename stem | Canonical source | Pages | Registry rows | Disposition / next evidence |
|---|---|---:|---:|---|
| L003 birrell2021 | L003 | 14 | 948 | Existing GMP coupon posterior; ASTM Grade 60 not project rebar. |
| L007 1-s2.0-S014102962301115X | L007/R02 | 13 | 18 | E-SFI 3D validation; reproduce source wall tests, then X-wall failure. |
| L010 buildings-16-00711 | L010/R05 | 38 | 23 | FVD Maxwell model and catalogue; qualify project device separately. |
| L012 1-s2.0-S0267726125004932 | L012/R07 | 12 | 43 | BRB fatigue/Steel02 test evidence; do not transfer capacity by default. |
| L022 1-s2.0-S0267726126004884 | L022 | 16 | 376 | Controlled rocking wall and higher-mode study; fixed-base comparison only. |
| L027 2021-Optimaloutriggerlocations... | L034, NOT L027 | 17 | 390 | Previously identified 2021 work; export has garbled font encoding. Do not use it for new values or claim L027 2023 read. |
| L033 chen2010 | L033 | 9 | 7 | Linear beam/rotational damper design curves; compare only. |
| L041 bathe1985 | L041 | 17 | 0 | Plate bending benchmark; no numerical row claim; original figure/BC verification and native plate reproduction pending. |
| L042 Alhaddad 2020 | L042 | 30 | 0 | Topology review; no universal optimal outrigger location. |
| L044 3_paper_2010 | L044 related version only | 10 | 0 | Uploaded work is Schwer SMiRT 20 (2009), paper 2010, not the indexed 2006 conference version. Preserve version distinction. |
| L047 1-s2.0-S2352710221008044 | L047 | 18 | 23 | Table 1 confirms CoR 0.4, thickness modifier 0.63, out-of-plane Poisson 0.25, density default 0; not FSAM parameters. |
| L048 dvorkin1984 | L048 | 13 | 0 | Existing shell benchmark document; native project force transfer not verified. |
| L049 buildings-16-03751 | L049/R09 | 19 | 496 | Circular-tube surrogate; not SHS or BRB qualification. |
| L055 1-s2.0-S2352340919311588 | L055 | 12 | 5 | Separate tables and protocols exist; preserve CPD, CPS and work definitions. |
| L056 Lin 2018 | L056 | 23 | 40 | Existing single-BRB outrigger example; not multi-outrigger building qualification. |
| L060 94-0006 | L060 | 244 | 317 | Cover dates report March 14, 1994; index June date may be catalog metadata. Seven pages flagged no text; retain prior partial-read status and verify original scan before changing bibliography. |
| L070 Attard-Setunge 1996 | L070 | 10 | 2 | New opt-in peak strain evaluator using existing registry, Eq. 9/10. |
| L071 14_08-02-0067 | L071 | 8 | 0 | Existing C08 sensitivity citation; Eq. 3.1 requires actual hoop and concrete inputs. |
| 10518_2026_2696_MOESM1_ESM | L002 candidate supplement | — | 0 | Appendix captions for 27 pushover models, Figs. 12–18; absent plots and symbols. Parent identity and numerical content pending original supplement. |

### Private export fingerprints

| Source export | SHA-256 |
|---|---|
| L003 | 4774ec8e39591d0eef39fa63c99bbfb5c9cf0d7bba8f405f410cab135908c5a3 |
| L007 | 2d10ff80e39d21aba69d197e4cc360eb798e1c4ab8c4aa7524e4cb7442f9f891 |
| L010 | 9c18cdbb8d66f6e0e33999a47d2d4944610cd6f97037ff843d3bd5662d461b93 |
| L012 | a1995bea0e9459c72498dd80d431fc58e1f3784d4de1f6862375d1dd31f43b77 |
| L022 | ede7e5ee02c624b34165bcbbf8f6ef695c3b492892e485d6b23d4686fa9a0f77 |
| L027 label (L034) | 2238f23632a84a23c7570207fbde4dfa3597763f6924e4812832baece606b8b6 |
| L033 | f69db83af03e3ff38db701fb59e9df1ac646475d0f2b6c9525bc1c0586fc233d |
| L041 | 7fcb7ccdc76f38f56461644be1017a437baf587ff06c862af786ef3891653b0f |
| L042 | 64dc0d9f0c0cd19c9bcfecee558a0c7cbc3570c6f7389ecc058f0d6451f14063 |
| L044 label (2009) | 045e90456b59d4d5f3d1c9ddb6c9d391c356fe4449dfd1d3de58b1b0f8167c0a |
| L047 | b48a8a7e7338a1bf7bdfe13f26e1d9e2d9dff4dadcb894e45665df853cf586f6 |
| L048 | be6df3760cbf06f9477f2f78ae7657992b5a73441ada5313e63d08293bdb0b29 |
| L049 | 792fb902942535bbd5bdfbd1872fa553c4d34e52547a8b7cd8be15952378263a |
| L055 | a7e4d3b0b3172ed16ec49193665cdc96090eecc9017f13cc13bf43a8378f6794 |
| L056 | d7dec30a2afe046f530749732a81968552de159a1d4e69bcb64b94a2850e69fc |
| L060 | 63abb232ededac345eb2af4711cde92ea15b640d8f8f81a3031ece7f47537904 |
| L070 | b1f1a534d51de30d92dc58b6db6e682428e8444a8827c1c7042c92fc42348881 |
| L071 | e83478c99fb102fe8d354ff55dbd697cd4f6501e69c99519f231c26af7b7b47b |
| Appendix | 1cedc8ba7ef1c09c67743c66d337769c2cdffa04fe3e8d281f3d83bfd9824ad3 |

## Implemented candidate: L070

The registry already holds the two Eq. 9/10 coefficients 4.26 (crushed) and 3.78 (gravel); no duplicate registry rows. Previously available as generic values, now used by a typed opt-in evaluator in [literature_parameter_sets.py](../components/sections/literature_parameter_sets.py). Inputs are cylinder strength and modulus in MPa, explicit aggregate type; output is positive peak compressive strain magnitude, not a signed OpenSees input. The source describes model scope 20–130 MPa and experiments 60–130 MPa. Eq. 9 predicts 0.00203632 for Table 3 mix eH (60 MPa, 45100 MPa); paper reports 0.0021 (comparison, not exact fit). No full confined/cyclic constitutive law implemented, no default or project-specific parameter changed. Regression tests cover the mix, gravel equation and invalid inputs. Isolated local formula fixture passed three tests; full repository tests and native evidence not executed locally.

## Preservation and next gates

Read-first baseline: 32 physical supports + 44 wall mesh points, full gravity 1D+1L including assigned roof live, NBC Table 5-1 seismic weight separate. No source EDB/workbook SHA or native Windows ETABS/OpenSees runtime available in this review. No load, restraint, mass, wall topology, damper or project model edits. Source identity/selected equation checks are not native qualification. Full G04/G05/G06 qualification, first-step X-wall diagnosis, actual full-duration NLTHA, the 768.045 kN gravity residual, six-component force equivalence and model-specific NBC acceptance remain NOT_VERIFIED. Do not change any gate based on this audit.

## CI follow-up: citation-map synchronization

GitHub Actions run 47475456363 on candidate `54122ad03165669252e08220b1fefb1d996549c8` reported 3,725 passed, 1 failed, 11 skipped and 2,370 subtests passed. The sole failure was `tests/test_literature_code_map.py::LiteratureCodeMapTests::test_committed_map_is_current` (stale CSV and Markdown). The four other workflows succeeded. The corrective candidate incorporates main `61c31b2904bdeec70e8316ac472dcbaa07dfce40`, updates the L070 map row and totals to reflect the actual new code and test references, and preserves the citation generator and full regression check. The map projection is derived incrementally from the already committed main map and exact changed-source references; full-generator verification is delegated to the existing CI assertion, not claimed as locally executed. No project parameters or acceptance gates changed. Candidate verification remains pending until the fresh workflows complete.
