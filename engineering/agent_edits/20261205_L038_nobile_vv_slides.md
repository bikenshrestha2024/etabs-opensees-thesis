# 2026-12-05 L038 Verification and Validation (V&V), E. Nobile, University of Trieste lecture slides: full read, METHODOLOGY ONLY (nothing registered)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, .agents/skills/etabs-opensees-read-first/SKILL.md, engineering/rules/LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model value, card or default changed; EDB untouched.

Source: /mnt/user-data/uploads/b6c40899-VandV_-_L038.pdf, sha256 ec716cfaa2e1d3fe7d797cb3325419c0ba63202c1901299eabdee9565373cc86, 10 pages, text layer present.

## Coverage ledger
- Text (pdftotext -layout) opened and read for pages 1-10.
- Page images opened for pages 1-10 at 45 dpi (one montage) to confirm layout, boxes and figures (no tables of values exist).
- Index marker: READ_IN_FULL.

## Content relevant to the repo
- Slides 4-10: V&V definitions (verification per ASME 2006, validation per AIAA 1998), code vs solution verification, 'no validation without experimental data', standards list (ASME V&V 20-2009, V&V 10-2006, AIAA G-077-1998, ISO/IEC Guide 98-3, NISTIR 8298), error vs aleatory/epistemic uncertainty, four CFD error sources.
- Discrepancy (metadata only): every slide is dated '10 marzo 2021'; the index records the publication date 2025-02-27 (from the 2024-25 course upload name). Recorded here; the index date is not changed by this task.
- CFD/CHT framing; no structural numbers. Nothing registered.

## Applicability
CFD_CH_T_BACKGROUND_ONLY: definitions used as vocabulary (verification = solving the equations right, validation = right equations against experiment). Consistent with tools/build_nltha_vv_register.py, which already cites L038 for definitions only. No code change.

## Fix round (2026-12-05, review of 87e839f5)
- Resolution caveat: the page images were opened only at 45 dpi in one montage; they confirm layout, boxes and figures, not small print. The content was read from the text layer. READ_IN_FULL rests on the full text layer plus the layout check; nothing numeric is registered from this paper.

### Cannot verify
- That every page claimed here was opened is a process claim; the reviewer confirmed page counts and content.
