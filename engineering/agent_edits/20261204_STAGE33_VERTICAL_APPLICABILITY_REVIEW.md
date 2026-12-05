# Stage 33 — vertical applicability scoped review, 2026-12-04

Editor OpenAI ChatGPT (GPT-6.2). Base `d62ad136316520b61f306420337d3ac9b6a66e4a`. Read-first triad matched to unchanged previously read blobs. 32 physical supports + 44 mesh points, full gravity 1D+1L including applicable roof live and separate NBC Table 5-1 mass preserved; 12 m X-wall and solver settings untouched. No actual source model or native run available; no private data uploaded.

| File | Review coverage |
|---|---|
| 33_NBC105_VERTICAL_APPLICABILITY_REVIEW.py | Complete 24 baseline lines |
| components/nonlinear_time_history/nbc105_horizontal_input.py | Complete 119 baseline lines |
| tests/verify_nbc105_horizontal_input.py | Complete 59 baseline lines |
| components/nbc105/clause_04_seismic_hazard.py | Vertical cases, zoning and coefficient functions |
| tests/test_nbc105_clause04_parity.py | Relevant vertical parity and no-load-application guards |
| components/inputs/output_contract.py | Source-overwrite and atomic JSON helpers |
| docs/programs/33_NBC105_XY_YX_VERTICAL_AND_SCALE_GUIDE.md | Complete 128 lines |
| docs/source/components/nonlinear_time_history/nbc105_horizontal_input.py.md | Complete |
| docs/examples/NBC105_Vertical_Feature_Check_Template.json | Complete |
| docs/nbc105/clause_04_seismic_hazard_matrix.md | Complete |
| downstream caller search | vertical review called by Stage 33; horizontal helper callers Stage 38/engine unaffected |

Official DUDBC NBC 105:2025 PDF page images reviewed, printed pages 27,45,46,47. §4.3 five criteria and Eq.4.3(1) confirmed, including nearly-horizontal cantilever/prestressed members. §9.3.1 and §9.3.2.1–4 confirm separate 3D modelling and horizontal pair requirements. Use [official PDF](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf). Corrected worked guide multiplication 9.81 x 1.45 = 14.2245, not 14.2196425. No native formula or scale changed.

Findings and corrections: ambiguous duplicate JSON keys and malformed values rejected; canonical descriptions reused; explicit tri-state result and all answers retained; legacy horizontal capability flags retained but not approval; optional declared Z evaluated by canonical coefficient, never applied; exact input SHA and atomic report, existing source guard retained. Exit code 0 remains declaration-only; exit 2 means trigger or unknown. Three regression methods (243 tri-state subcases, malformed and coefficient tests, CLI source snapshot/exit/unchanged-report checks) added; exact-head CI required. Generated literature map line count synchronized, tags unchanged. Actual project drawings, spans, transfer supports, isolation, principal axes, site and vertical design decision NOT VERIFIED. No full dependency or GUI review, runtime measurement or native engineering approval. Concurrent source/destination mutation is outside the protection guarantee.

Follow-up review: use explicit BOM bytes in the CLI fixture and test source hard-link protection through the actual launcher. Four new regression methods in total. The hard-link test skips only if the filesystem does not support creating the link. No numerical or production-code modification in this follow-up.
