# 2026-12-05 — third Markdown intake

Baseline: `2fca7bd1eeac64b85a13df4418d48c9742c600dc` (PR #447 merged after all five CI workflows passed; 3733 passed, 12 skipped, 2374 subtests passed). Nine private Markdown files, 879 page headings including duplicate copy, 736 excluding that copy. SHA-256 hashes are for Markdown bytes only. No original PDF page-image review or full semantic reread claimed. No full texts redistributed.

## Identity and disposition

| Upload | Canonical source | Page headings | SHA-256 | Scope |
|---|---|---:|---|---|
| L024 | L024 | 17 | ca5e60e008ff56b2981c3589ce1eb9deb095200f76c42f2367c83281571647b4 | Zhou and Li, 2013; DOI 10.1002/tal.1098. Source-specific numerical comparison added. Steel scaled model, GB 50011-2010, SAP2000. |
| L001 | L001 | 17 | e459d487791cfcc8cbc055f76bb74d95b3398ed70405d86bc2b80d015cea1866 | Smith and Willford; existing force law and failure/sensitivity examples preserved. Wind emphasis; not seismic calibration. |
| L046 | L046 | 147 | f32955c7f7ca4b3db366f64266cedfad03e068e085d5d6e932292db1acb13d4e | TBI PEER 2017/06 version 2.03; revision history dates 9 Oct 2017. Existing 53 values; supplementary, not NBC. |
| Remaining vs Read | Historical register | 0 | b979caf11f525b7bdc3f2d1e800136be61afb3221209bb6dcba6017eefb69763 | Historical status snapshot; not authoritative for current read/implementation status. |
| L038 | L038 related dated version | 10 | 6f8e0d8cfe809c8f33b5affca8e05efc89c70f46087bfd5b49ce96341e86b7e2 | Nobile slides dated 10 March 2021, distinct from indexed 2025 version. V&V methodology only; preserve version difference. |
| wcms_890235 | Unindexed equipment datasheet | 1 | b5e91ceafbc215cc4181363a000c9e8d34227b59af80b9ce3ceb1330c7e07d30 | C369N ultrasonic pulse velocity tester catalog sheet; not an ILO report or material calibration. No engineering constants adopted. |
| L053 | L053 | 401 | 2e019c0e41315001ac6fc9fe35d8d3704865af29a11822d8e2e95f86b9a2eea5 | PEER 2008/08; existing 16 registered brace values and selectable model. Chapter 4/9 prior scope retained; no new fatigue qualification. |
| L006 | L006 | 143 | ee2d171fe7cc13f8b81422e5a6cff94cdd8b8e64d3dabf37bbb18a242b8a4f7b | PEER 2015/12; existing 51 canonical values. Preserve specimen vs project boundary. |
| L043 filename | L006 (duplicate) | 143 | ee2d171fe7cc13f8b81422e5a6cff94cdd8b8e64d3dabf37bbb18a242b8a4f7b | Byte-identical copy of L006. L043 journal article remains separate, with 52 existing values. |

## L024 benchmark integration

The supplied export identifies Ying Zhou and Hexian Li, DOI 10.1002/tal.1098. Register 26 values from Sec. 2.1, Tables 1, 7 and 8 (PDF pages 5, 6, 15, 16), in the existing canonical registry. The source's coefficient is 10000 N/(m/s)^0.2, i.e. 10 kN/(m/s)^0.2; the new unit conversion is limited to the same SI velocity basis. Use exponent-aware conversion for mm/s. Table 7's positive printed effect is inconsistent with the sign in its heading: preserve printed values separately and compute reduction as (without-with)/without. Table 8 reports extra damping only for 0.22g and 0.4g; missing results stay None, not zero. Mode 1 is 0.485 s without and 0.667 s with dampers; different connections alter stiffness, so this is not a pure damping comparison. Table 2 uses different mode numbering from Table 1; not combined. The source's original shaking-table records were not available to its authors; their numerical records and connections differed from the shaking-table tests. Treat these as published numerical reference targets, not direct experimental reproduction or NBC acceptance.

Two typed reference accessors and two regression methods added to existing modules. Generated numerical and citation outputs updated by deterministic incremental projection, with independent full-generator check required in CI. No local full-suite execution claimed.

## Other source applications

- L001: existing 13 registry rows and force/failure helpers remain the canonical owner; no duplicate values.
- L046: retain v2.03, Tables 4-2/4-3 and Sections 6.7/6.9 reference criteria; individual-run rejection conditions 0.045 transient and 0.015 residual are supplementary TBI limits, not NBC thresholds. Preserve existing 53 rows.
- L053: retain existing corotational fiber brace option and its limitations (global buckling, not validated local buckling or fracture); do not mix specimen Steel02 values with Fe500 project data.
- L006: retain PEER specimen-specific FSAM/concrete/steel source purity and existing 51 rows; L043 upload does not authorize changing journal-source values.
- L038: distinguish code verification, solution verification and experimental validation; numerical convergence alone cannot establish validation. Dated lecture version is not silently reindexed.
- C369N: UPV is an indirect indicator; no compressive strength inferred without actual calibrated measurements. Historical read-status register does not downgrade newer evidence.

32 physical supports + 44 wall mesh points, 1D+1L full gravity including assigned roof live, NBC Table 5-1 separate seismic weight, native source hashes and all acceptance gates preserved. No material card, physical topology, solver or loading default changed. EDB/workbook identity and native Windows ETABS/OpenSees execution unavailable. First-step wall failure, native force equivalence, full-duration NLTHA and NBC acceptance remain NOT_VERIFIED.
