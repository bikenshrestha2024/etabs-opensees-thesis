# Engineering questions and answers — review index

**Project** 25-storey asymmetric high-rise, ETABS-to-OpenSeesPy, NBC 105:2025. **Updated** 2026-12-25. Engineering acceptance remains open.

The canonical `REVIEW_MAIN/00_MODEL`, `01_GRAVITY`, `05_LINEAR_TH`, `06_NONLINEAR_TH` and `07_TIME_HISTORY` issue records remain authoritative. The Q&A entries here explain assumptions and direct readers to those issues; they do **not** replace result logs or move any historical evidence.

## Categorized Q&A navigation

| Category | Question | Answer / authoritative record | Acceptance |
|---|---|---|---|
| [01_CODE_BASIS](01_CODE_BASIS/README.md) | Which code governs seismic analyses? When may IS 16700 be used? | NBC 105:2025 for seismic methods, combinations, demand and checks; IS 16700:2023 §7.2(d) for compulsory project initial EQ P-Delta cases; IS Table 5 conventional slab bending | **Adopted policy; amended IS text pending** |
| [02_PDELTA_INITIAL_STATES](02_PDELTA_INITIAL_STATES/README.md) | Why not retain ±1.5EL under every bidirectional record? What is tangent-stiffness versus full-state continuation? | [Detailed signed-EL versus gravity-equilibrium explanation](02_PDELTA_INITIAL_STATES/01_SIGNED_EL_VS_GRAVITY_START.md) | **Method reviewed, native state transfer open** |
| [03_GRAVITY_MASS](03_GRAVITY_MASS/README.md) | Is NBC §5.2 gravity the same as the full 1D+1L benchmark or IS initial P-Delta load combination? | Three purposes, independent load-pattern ledgers and support-reaction checks | **Source-load identity pending** |
| [04_ETABS_OPENSEES](04_ETABS_OPENSEES/README.md) | Can ETABS's initial-case tangent stiffness be directly copied into OpenSees NLTHA? | Static linearization and full nonlinear constitutive-history continuation are different; see source/test crosswalk | **Not certified** |
| [05_TIME_HISTORY](05_TIME_HISTORY/README.md) | What must be preserved when switching from gravity to ground motion? | Converged gravity, `loadConst`, `wipeAnalysis`, new excitation patterns, baseline reference, paired XY/YX | **Requires native end-to-end checks** |
| [06_STIFFNESS](06_STIFFNESS/README.md) | How is the stiffness of members and storeys calculated? Is any storey soft? | NBC Table 3-1 factors, storey stiffness K = V/δ, Excel and Word files with formulas, clauses, sources and comments | **Corrected on 26 December: M3 has soft storeys 10 and 11 in X. Weak storey strength check still open** |
| [07_DAMPER_SIZING](07_DAMPER_SIZING/README.md) | Is the damper size right for the present buildings M2, M4 and M6? | Eight full earthquake pairs, both orientations, six sizes, Excel and Word files with sources and comments | **Cd 5,200 passes with elastic members. Nonlinear trials still running** |
| [08_WALL_STEEL_PLATES](08_WALL_STEEL_PLATES/README.md) | Why do the walls hold a steel plate, and which one? | One 28 mm plate in every wall pier of M0 to M6, checked by AISC 341 and beside NBC 105:2025 Annex A §5.2, ACI 318-25 and IS 16700 | Research output. AISC 341-22, studs and crossings open |

## Native EQX/EQY evidence ZIP · 2026-12-07

The read-only ETABS launcher now stages and verifies its review ZIP before publishing it under the extraction's `07_EXPORT_ZIP`. It checks the entire member list and compares the manifest bytes, file sizes and SHA-256 digests. Exports in the same second receive distinct numbered folders. If packaging fails, the extracted tables and error log remain available while the final ZIP path stays empty. [Evidence paths and checks](02_PDELTA_INITIAL_STATES/01_SIGNED_EL_VS_GRAVITY_START.md#q9-how-should-the-gui-and-result-folder-label-these-branches) · [Test evidence](../../engineering/agent_edits/2026-12-07/09-native-eq-evidence-zip.json)

## Recording evidence for a question

State the question, short answer, rationale, applicable source edition and clause, and practical implication for ETABS or OpenSees. Link the owning issue and evidence, and record the owner and verification status. The signed initial-state answer identifies the current files and reported fields for each workflow. [Saved evidence locations](02_PDELTA_INITIAL_STATES/01_SIGNED_EL_VS_GRAVITY_START.md#q9-how-should-the-gui-and-result-folder-label-these-branches) · [Review case template](../90_TEMPLATES/ISSUE_TEMPLATE.md)

### Related canonical documents
- [P0 initial-case code hierarchy](../00_MODEL/20261113_NBC_IS_INITIAL_PDELTA_CODE_HIERARCHY.md)
- [P-Delta gravity handoff](../07_TIME_HISTORY/20261113_NBC_GRAVITY_PRELOAD_TO_EQ_TRANSIENT_DECISION.md)
- [Primary code and two IS exceptions](../../KNOWLEDGE_BASE/06_COORDINATED_RUNBOOK/NBC105_GOVERNING_CODE_MATRIX.md)
- [Thesis acceptance gates](../../docs/00_THESIS_ACCEPTANCE_GATES.md)

**Security:** never commit source EDB, private model workbooks, raw earthquake records, sensitive local paths, licensed standard PDF, watermarks, personal identity or unredacted exported case packages to the public repository.
