# 2026-12-05 L002 Akalp et al. 2026 (Bull. Earthq. Eng.): main paper NEEDS_CONTEXT; electronic supplement ESM1 read and registered (CONTEXT ONLY)

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, .agents/skills/etabs-opensees-read-first/SKILL.md, engineering/rules/LITERATURE_VALUES_AND_NLTHA.md). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. No model value changed.

## Main paper: NEEDS_CONTEXT
- Missing: the article PDF s10518-026-02696-2 (doi:10.1007/s10518-026-02696-2; index PDF_inventory 'uploaded:s10518-026-02696-2_2.pdf').
- Searched 2026-12-05: every file name in /mnt/user-data/uploads (190 files plus subfolder 2/) for '2696', '10518', 'Akalp'; whole filesystem by name 's10518-026-02696*'; the text of pages 1-2 of every uploaded PDF for 's10518-026-02696'. The index row and LITERATURE/UPLOAD_INVENTORY.md carry no sha256 for this PDF, so a hash match was not possible; sha256 of all uploads was computed anyway (no other identification). Only the supplement below was found.
- Nothing from the design procedure (constants, equations, limits) is registered; the index row stays not read.

## Supplement ESM1 (present)
Source: /mnt/user-data/uploads/3dc581c5-10518_2026_2696_MOESM1_ESM.docx, sha256 daaa82b682e1f5fcfb2d3465278b5bde9b03150b0937c9261f28a6ce376bc717. Content: one appendix paragraph and seven captioned figures (Fig. 12-18 in the document's cached caption numbers; LibreOffice re-numbers them 1-7 when it recomputes the SEQ fields), each an EMF image with four buildings: 3D model and critical-direction pushover curve with its bilinear fit.

### Coverage ledger
- docx text (pandoc) read in full: the appendix paragraph and seven captions.
- All seven EMF images: every text record decoded (EMR_EXTTEXTOUTW). Axis numbers are plain text; the four labels per panel (Delta_y/H_tot, V_y/W, Delta_d/H_tot, V_d/W) are Cambria Math glyph-index runs; glyph ids 882-891 are the digits 0-9, 484 the decimal point, 936 '%'.
- Rendering: the docx converted to an 8-page PDF by LibreOffice (text layer of all 8 pages extracted). Opened as images: page 1 (90 dpi), page 2 both halves, page 3 top half, page 4 top half, page 6 both halves (150 dpi). Pages 5, 7, 8 and the lower halves of pages 3 and 4 were NOT opened as images. In the rendering the label glyphs are garbled, so no number was read visually.
- Panel assignment: the label glyphs carry positions in the rendering; the digit multiset of each panel matched exactly one EMF label set for 26 panels; F5 (one glyph lost in rendering) was assigned to the remaining set. The EMF drawing order is not the panel order (for example its F10 position holds F9's labels).
- Visual check of the assignment against plotted yield and target points (ratio Delta_d/Delta_y and V_d/V_y read by eye from the curves): F1, F5, F9, F10, D5, D6, D7, D8 agree to about 5 percent. The other 19 panels rely on the position match only.

### Registered (prefix `akalp2026_esm.`, source L002, 108 keys)
27 buildings (F1-F11, D1-D16) x {dy_H_pct, vy_W_pct, dd_H_pct, vd_W_pct}, stored as printed percent (unit "1"), DIRECT_PUBLISHED (supplement labels). D10's Delta_d/H_tot is printed '0.8' and D7's V_d/W '24' (one or no decimal), kept as printed.

### Registration ruling (task 6 fix round)
The constraint 'absent PDF -> register nothing' was read against the brief, which asked for the supplement. Coordinator ruling: the 108 supplement keys stay under L002; nothing from the main paper is registered. Every key's meaning now states how its panel was assigned: matched by glyph position (26 panels), F5 BY ELIMINATION, and whether it was eye-checked (F1, F5, F9, F10, D5, D6, D7, D8) or NOT eye-checked (the other 19).

### Tests (class TestAkalp2026Supplement)
- 27 buildings x 4 labels with source L002 (rejects a missing or extra building; it cannot detect ordering).
- (fix round) For the 8 eye-checked panels, Delta_d/Delta_y and V_d/V_y from the labels match the ratios of the plotted points read by eye (10 and 6 percent): independent of the transcription; rejects assignment by EMF drawing order (F9's set on F10 gives a drift ratio 3.98 against 3.29 read from the curve, asserted to fail). Replaces the earlier six echo-only value checks.
- Target beyond yield in drift and shear for every building: rejects interchanged yield/target labels.

### Applicability
Context only. These are 2-8 storey RC buildings analysed with the main paper's (unread) procedure; the yield and target drifts are not transferable to the 25-storey thesis model and are not used by any code path.
