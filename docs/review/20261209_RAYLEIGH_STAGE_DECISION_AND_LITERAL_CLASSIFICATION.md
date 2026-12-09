# 2026-12-09 — Rayleigh output stage decision and stage-literal classification (static)

Base: `085af45` plus later main commits. SOFTWARE_ONLY. Code, paths and readers unchanged. Prompts applied: `00_SHARED_PREAMBLE` (with section 1a), `01`, `02`, `06` (evidence before hypothesis).

## Part A — Where should the Rayleigh output live?

**Which "Rayleigh".** The repo uses the word for two things. `components/modal/rayleigh.py` is the NBC 105:2025 §5.1.1 Rayleigh *period estimate*. The Rayleigh *damping* coefficients live in `components/sections/rayleigh_damping_charney2008.py` and the NLTHA modules. Only the first is in question.

**What NBC 105:2025 says (official PDF, read via fetch on 2026-12-09; the page text is OCR and partly garbled, so the formulas were also checked against the repo's clause module).**
- Clause 5.1, printed p. 28: the fundamental translation period may come from the Rayleigh method (5.1.1) or from the empirical equation; the empirical value is amplified (5.1.3) and compared with the Rayleigh value, and the lesser of the two is adopted for the design action.
- Eq. 5.1(1): T1 = 2π sqrt[ Σ(Wi di²) / (g Σ(Fi di)) ], with di the elastic horizontal displacement of the centre of mass at level i ignoring torsion, Fi the lateral force at level i and Wi the seismic weight. The clause does not say how Fi is obtained.
- 5.1.2: empirical T = kt H^0.75, with kt = 0.075/sqrt(Aw) for concrete shear-wall buildings. 5.1.3: factor 1.25.

**Decision (recommended): keep the Rayleigh output in `03_ESM`.** Reasons: (1) the code uses the Rayleigh period only to fix the design period for the equivalent static action, through the lesser-of rule; (2) the repo's Rayleigh runner seeds its Fi with the ESM floor forces at the amplified empirical period (code §6.3 distribution) and reads the ESM story-weight ledger, so its inputs and consumers are ESM objects; (3) `04_MODAL` holds eigenvalue results, and a Rayleigh quotient is an approximation, not a modal analysis, so putting it there would mislead; (4) moving it is a writer-plus-reader migration with 100+ references and no engineering gain. Nothing to change. If you later want a modal-side view, publish a link or index entry in `04_MODAL`; do not move the ledger.

**Calculation review (static).**
| Check | Result |
|---|---|
| `rayleigh_period_s` against Eq. 5.1(1) | Same form, g = 9.81 from the shared constant, Wi must be positive, inputs finite, sums positive |
| SDOF hand check (m = 100 t, k = 4000 kN/m) | Analytic 0.99346 s, code 0.99346 s |
| Two-storey hand check (W 1000/1000 kN, F 50/100 kN, d 0.010/0.025 m) | Hand 0.98617 s, code 0.98617 s |
| Empirical and amplified period | `empirical_period_s` uses kt = 0.075/sqrt(Aw); `amplified_period_s` rejects any factor except 1.25; example H = 95 m, Aw = 30 m² gives 0.4167 s and 0.5208 s (illustrative inputs, not the project values) |
| Lesser-of rule | `adopted_period_s` returns the lesser value and refuses to fall back to the empirical period when no Rayleigh period is supplied |
| Displacement basis | `TORSION_SUPPRESSED_CONSTRAINED_FLOOR_NODES`, matching "ignoring torsion" |
| Tests | 30 passed, 3 skipped, 13 subtests (8 Rayleigh test files). Three other test files that import `openseespy` could not be collected here |
| Weights | Wi from `seismic_weight_kN` (Table 5-1); not re-derived here |

Open points, none a defect: (i) the clause leaves Fi unspecified, so the ESM-seeded force vector is a documented project choice, not a code requirement; (ii) the 25-storey model's actual Rayleigh result needs a native run on the Windows machine; (iii) I did not read the remainder of the NBC PDF past the first 100,000 characters of text.

## Part B — Classification of stage-literal files

Method: the 33 files in the ownership audit's legacy-reference queue plus the 37 files that contain a literal stage folder name or `OpenSees_Analysis_Results` (union 55; 15 are in both). An AST pass classified how each literal is used; 16 files were then checked by hand and 39 remain heuristic. Full table: `20261209_STAGE_LITERAL_CLASSIFICATION.csv` (columns: path, class, verification, in queue, has literal, note).

| Class | Files | Meaning |
|---|---|---|
| STAGE_ROOT_HANDBUILT_WRITER | 7 | Builds a stage root by hand (`export_root_for(x)/"05_MRSM"` and similar) and writes or creates runs below it |
| READER | 14 | Reads or resolves a stage path |
| CONSTANT_OR_FILTER | 9 | Stage names in tables or comparisons |
| READER_LEGACY_FALLBACK | 4 | Reader that also tries `OpenSees_Analysis_Results` |
| AUDIT_TOOL | 6 | Audits and checks |
| LEGACY_NAME_ONLY | 6 | In the queue for a legacy name but no stage literal found by the heuristic |
| LABEL_OR_DOC | 4 | Text or docstring only |
| LAYOUT_OWNER | 2 | `output_layout.py` and `project_output_layout.py` |
| MIGRATION_TOOL_WRITER | 1 | `tools/repair_project_output_layout.py` |
| NAME_COLLISION_REVIEW_MAIN | 1 | `opensees_nbc_sync.py` writes `REVIEW_MAIN/02_ESM` |
| TEST_FIXTURE | 1 | A verification-studio test |

**The seven hand-built stage-root writers** (OpenSees_Workflow_V144.py, `etabs_table_bundle.py`, `export_mirror.py`, `reaction_case_registry.py`, `modal/gui_and_reports.py`, `response_spectrum/model_analysis.py`, `ui/application.py`) all use the correct stage for their content, and the runs below the roots go through `create_case_run`. They do not call `canonical_stage_folder(...)`, which already resolves a stage key without creating directories. A later PR could swap the literals for that call; it would change no path and needs tests on each GUI default. Not done now.

**Numbering note (informational).** `REVIEW_MAIN/` has its own historical numbering (for example `02_ESM`, `03_GRAVITY`, `04_MODAL`) that differs from the export stage numbering (`03_ESM`, `02_GRAVITY`, `04_MODAL`). It is evidence storage, not an export stage, and I did not rename anything.

## Verdicts
Software: Rayleigh tests and strict audit pass (see commit). Numerical: hand checks of the Rayleigh formula pass; the project's own Rayleigh period is not verified here. Native: not run. Engineering acceptance: unchanged.

## Next single action
Optional small PR (needs your go-ahead): replace the seven literal stage roots with `canonical_stage_folder`, with a test per GUI default. Otherwise continue the folder review at `components/`.
