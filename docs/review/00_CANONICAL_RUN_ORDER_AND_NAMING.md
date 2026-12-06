# 00 — Canonical execution map and safe naming

This map is an **engineering dependency order**, not an automatic run-all batch.
It supersedes casual filename sorting and is designed to preserve old scripts
until tests establish that their imports and outputs can be migrated safely.

## 00–09 evidence sequence

| Stage | Canonical entry | Required output before progression |
|---|---|---|
| 00 Provenance | `19_NBC105_RC_DUAL_C_D_TARGETS.py`, `29_SOIL_C_NLTHA_PREFLIGHT.py` | Soil C target/record SHA, proper Z/I/Omega and 8 complete A/B pairs; YX planned; Gorkha/Loma notes |
| 01 Import/geometry | `01_MAIN_GUI.py`, `02_INPUT_READINESS.py`, `16_AUDIT_LOAD_CONNECTIONS.py` | Verified ETABS export, wall openings, diaphragms, source mass, real member assignments |
| 02 Materials | `06_MATERIAL_PARAMETER_SETUP.py` to `15_LITERATURE_COMPONENT_DEMO.py` | Experimental source cards, 3D wall, FVD/BRB native device check, actual rebar register |
| 03 Gravity/PDelta | `17_GRAVITY.py`, `25_TRACE_FAILED_ELEMENT.py` | Converged preload, mass/reaction balance and valid geometrical nonlinearity |
| 04 Modal/time step | `18_MODAL_ULS_SLS.py`, `20_NBC105_PAIR_SPECTRUM_AUDIT.py` | Real T1 and Tn90 X/Y and damping mode selection; record dt and 0.05–6 s coverage |
| 05 Linear cross-check | `22_EQUIVALENT_STATIC.py`, `23_RESPONSE_SPECTRUM.py`, `24_LINEAR_TIME_HISTORY.py` | Structural model and dynamic response cross-check, not a replacement for NLTHA |
| 06 Isolated nonlinear | `27_BUILDING_NONLINEAR_TRIAL.py`, `26_NLTHA_TRIAGE.py` | ZERO/X/Y probes, earliest X-wall failure traced, no artificial convergence claims |
| 07 Production NLTHA | `28_NONLINEAR_REVIEWED_MODEL.py`, `31_DIRECT_EXISTING_NLTHA.py` | 8 motion pairs, each XY/YX in separate fresh domains, full nonlinear accepted-state record |
| 08 Model comparison | `33_COMPARE_OUTRIGGERS.py`, `30_SOIL_C_NLTHA_RUN_MATRIX.py` | 112 configs × 2 orientations = 224 **intended** analyses (ULS/SLS, M0–M6), comparisons only from completed cases |
| 09 Interpretation | `32_NONLINEAR_PERFORMANCE.py` | physical acceptance tables, drift/torsion/member limits, FVD/BRB forces and energy, actual thesis plots |

## Cross-stage evidence dashboard (read-only)

After obtaining **actual files and native evidence**, run
`34_THESIS_EVIDENCE_DASHBOARD.py` to generate an Excel-compatible CSV,
JSON and optional Matplotlib audit figure. Its file SHA256 checks and ordered
user-declared stages are **identity screens only**, not physical validation or
NBC 105 code approval. Continue using the stage-specific native gates below.
See [dashboard guide](../programs/37_THESIS_EVIDENCE_DASHBOARD.md).

## Root numbering policy

- Current canonical tools are listed in [the launcher index](../programs/00_PROGRAM_INDEX.md). Begin with the [start page](../../00_READ_FIRST_RUN_ORDER.md).
- Root launchers use consecutive display numbers. The [migration guide](../00_WORK_ORDER_RENAME_MAP.md) records historical names accepted by `tools/run_workflow.py`.
- **Do not mechanically rename historical aliases or internal `components/` imports**. A safe migration requires an import/call graph, launcher smoke tests, known Windows references and retained source hashes.
- All *new* engineering code goes into stable named packages under `components/`, not `V171, V172` root forks; new numbered launchers require the guide and test.
- Historical results belong in immutable versioned archives; source files and experiment provenance must not be rewritten to improve appearance.
- Source guide naming: `docs/source/<same Python path>.md`; launcher guide naming `docs/programs/<same stem>.md`. Machine-readable result artifacts go in local analysis output folders rather than root GitHub.

## How to update the review inventory

```powershell
python tools/audit_active_repository.py --output audit/active_inventory.json --fail-on-missing-canonical --strict-numbering --strict-navigation --tracked-launcher-references
python tests/verify_active_repository_audit.py
```

The JSON contains **module names, code line counts, SHA256, top-level symbol/line map, imports, syntax exceptions, missing individual guides, canonical launcher existence and duplicate-number aliases**. Root launchers and compatibility facades are compiled as well as components, tests and tools, without executing them. It is a static coverage register, not actual semantic line review, experimental calibration or NBC compliance.

For each module, after the static index, add a review ledger item with: exact lines, structural hypothesis, unit conventions, source clause/DOI, native test, accepted model state, reviewer and remaining blocker.

[Migration verification](20261204_WORKFLOW_MIGRATION_VERIFICATION.md) · [Full physical code review](00_ACTIVE_CODE_ENGINEERING_REVIEW.md) · [RTFC prompt](../../.github/prompts/soil-c-nltha-rtfc.prompt.md)
