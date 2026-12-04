# Stage 34 — scoped review, 2026-12-04

Editor: OpenAI ChatGPT (GPT-6.2). Base: `45c6b82a29e857a4993b7602a190848c44dc9133`. Read-first contracts matched to the previously read unchanged blobs; 32 physical supports, 44 mesh points, full 1D+1L including assigned roof LL, and NBC Table 5-1 preserved. No private data or physical model changes.

| File | Scope |
|---|---|
| 34_NBC105_RC_DUAL_C_D_TARGETS.py | Complete 20 baseline lines |
| components/response_spectrum/nbc105_dual_target.py | Complete baseline source |
| tests/verify_nbc105_dual_target.py | Complete 55 baseline lines |
| tests/test_nbc105_clause04_parity.py | Relevant dynamic shape, target, table and rejection tests |
| components/nbc105/clause_04_seismic_hazard.py | Relevant Table 4-1, shape, Z and site qualification helpers |
| components/nbc105/clause_05_dynamic_characteristics.py | Table 5-2 row 19 and factor accessor |
| tools/plot_results.py | Target caller located; full caller review pending |
| docs/programs/34_NBC105_RC_DUAL_SOIL_C_D_TARGETS.md | Complete |
| docs/source/components/response_spectrum/nbc105_dual_target.py.md | Complete |

Official PDF: https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf. Actual page images inspected for printed pp.23,24,32,46. Existing C/D equations and factors confirmed; no alternative spectrum or code interpretation introduced. Changes: canonical owner delegation, one factor validation per export/comparison, exact serialized grid and resource limit, malformed CSV rejection, explicit observed domain, manifest hashes. Existing output filenames preserved. Tests written; exact-head CI pending. Benchmark and native/site-specific acceptance pending. Actual EDB/workbook, soil Vs30, hazard/importance classification, original SeismoMatch targets/scaling evidence unavailable. No source motion changes. The standalone plot caller and full dependency chain were not exhaustively inspected; bundle publication remains nontransactional.

## Follow-up caller review and isolated numerical witness

Inspected the actual `plot_spectra` body (baseline lines 413–463), CLI soil choices and CSV helper. Found that the plotter expected `period_s` while Stage 34 exports `T_s`. Consolidated parsing with the canonical loader; kept the legacy alias, rejected simultaneous period columns and added a direct plot-entry regression. Other plot routines were not reviewed in full.

Isolated local Python 3.13.5/Linux replay of retrieved old/new row preparation (not repository checkout or end-to-end file export): Z=.35, I=1, 0–6 s at .005 s, 2402 rows. Maximum unrounded absolute/relative difference 1.6653345369377348e-16 g / 6.804690144690542e-16; all serialized (T_s,Sa_g) rows exactly equal. Nine alternating repetitions, 20 batches per repetition: medians 2.9608 ms old and 2.2663 ms updated (1.3064x, 23.5% reduction). Excludes file I/O, hashes, metadata and native model; memory not measured. Exact-head CI still required. The witness and original timing were also posted on PR #415.

### CI citation-map reconciliation

Initial candidate `c8427ce04e6fde4f1bfefec1e2542753e8e744d8`: headless suite 3150 passed, 1 failed, 7 skipped, 1899 subtests passed ([run 47274796462](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/47274796462)). Sole failure was the committed literature-code map freshness test. The canonical DUDBC URL matches R10 in the research register. Inspected the generator and both R10 rows; the new source path is added in sorted order to MD and CSV, with existing match kinds, status and link basis unchanged. No citation validator bypass. Fresh exact-head CI required.
