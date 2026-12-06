# 2026-12-05 L044 An Overview of the ASME V&V-10 Guide, L. E. Schwer, SMiRT 20 (2009) paper 2010: full read, METHODOLOGY ONLY (nothing registered)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, .agents/skills/etabs-opensees-read-first/SKILL.md, engineering/rules/LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model value, card or default changed; EDB untouched.

Source: /mnt/user-data/uploads/566e9b97-3_paper_2010_-_L044.pdf, sha256 06560a3ef6faf55b63f578255147297f520ccae6dc874cf08643c74e8e29da9a, 10 pages, text layer present.

## Coverage ledger
- Text (pdftotext -layout) opened and read for pages 1-10.
- Page images opened for pages 1-10 at 45 dpi (one montage) to confirm layout, boxes and figures (no tables of values exist).
- Index marker: READ_IN_FULL.

## Content relevant to the repo
- Secs. 1-12: history of ASME PTC 60 / V&V 10 (guide approved 13 July 2006), key principles (verification precedes validation; hierarchical validation; intended-use specific; uncertainty in both simulation and experiment), conceptual -> mathematical -> computational model, calibration vs validation, code verification by manufactured solutions (beam example EI y'''' = w), calculation verification by mesh refinement (expected order, e.g. second order for the trapezoidal rule), validation experiments and metrics.
- Printed numbers are illustrative only (A36 minimum 36,000 psi; a hypothetical '18 percent +/- 6 percent at 85 percent confidence' metric; committee size < 30; guide 30+ pages): not engineering values for the thesis; nothing registered.
- Identity: this upload is the SMiRT 20 (2009) Division 3 paper 2010 version ('Reprinted by permission of ASME'); the index row describes the 2006 LS-DYNA Forum record of the same author/topic; the index note already says the text is not confirmed identical. Unchanged.

## Applicability
STRUCTURAL_VV_BACKGROUND_ONLY. Supports the repo's separation of SOURCE_CHECKED / NUMERICALLY_CONVERGED / ETABS_OPENSEES_MATCHED / EXPERIMENT_VALIDATED / CODE_ACCEPTED and its 'solver PASS is not acceptance' rule; already cited by tools/build_nltha_vv_register.py. No code change.

## Fix round (2026-12-05, review of 87e839f5)
- Resolution caveat: the page images were opened only at 45 dpi in one montage; they confirm layout, boxes and figures, not small print. The content was read from the text layer. READ_IN_FULL rests on the full text layer plus the layout check; nothing numeric is registered from this paper.

### Cannot verify
- That every page claimed here was opened is a process claim; the reviewer confirmed page counts and content.
