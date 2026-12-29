# LITERATURE — thesis source library

**Catalogued 2026-11-12.** Primary literature for the asymmetric-plan 25-storey RC core, damped-outrigger and OpenSees NLTHA thesis.

## Folder layout and contents

- [**Papers and building codes with clause, table, figure and page**](SOURCE_REFERENCES.md) — one row for each source with title, authors, year, DOI and every recorded place. The same as [CSV of sources](SOURCE_REFERENCES.csv), [CSV of places](SOURCE_LOCATORS.csv) and [Excel](../REPORTS/STUDIES/SOURCES/Papers_And_Codes.xlsx). Look up one source with `python -m components.validation.source_locators "NBC 105:2025" --clause 5.2`.
- [Papers still needed](PAPERS_STILL_NEEDED.md) — 26 December 2026, short list with DOI and purpose for finishing the thesis.
- [2026-12-13 FVD/FNA/NLTHA source intake](FVD/20261213_FVD_FNA_NLTHA_INTAKE.md) — 20 publications, six existing IDs and 14 new IDs; research-only applicability and verification gaps.

- [Thesis reading register](THESIS_READING_REGISTER.csv) records findings, page and table references, thesis application and reading depth. [Module value verification](THESIS_VALUE_VERIFICATION.md) has worked calculations for the Storey 13 FVD, wall, steel and seismic-weight inputs.
- [Direct-source value recheck](THESIS_VALUE_RECHECK.md) records the full-article checks and corrections, including the actual finite-stiffness Maxwell cycle energy.
- [2026-12-12 coupling beam and short-wall intake](../docs/validation/20261212_COUPLING_BEAM_INTAKE.md) — ten supplied publications, eight existing IDs, two new entries (L187–L188), selected reference benchmarks and lintel applicability safeguards.

- [2026-12-07 component literature integration](../docs/validation/20261207_COMPONENT_LITERATURE_INTEGRATION.md) — material and device sourcing, reference setups and project evidence gaps.
- [2026-12-07 supplied file inventory](../docs/validation/20261207_SUPPLIED_LITERATURE_FILE_INVENTORY.md) — file identities, duplicate editions and recorded reading coverage.

- [20261205_MARKDOWN_INTAKE_BATCH4.md](20261205_MARKDOWN_INTAKE_BATCH4.md) — 14 exports, converter-reported original hashes, edition separation, confined-concrete and steel/wall detailing reference integration.

- [20261205_MARKDOWN_INTAKE_BATCH3.md](20261205_MARKDOWN_INTAKE_BATCH3.md) — third intake fingerprints, duplicate PEER report reconciliation and L024 reference benchmark.

- [20261205_MARKDOWN_INTAKE_BATCH2.md](20261205_MARKDOWN_INTAKE_BATCH2.md) — 19 private exports, source identity, numerical additions and restrictions.

- [20261205_MARKDOWN_INTAKE_RECONCILIATION.md](20261205_MARKDOWN_INTAKE_RECONCILIATION.md) — private Markdown export fingerprints, source identity crosswalk and bounded L070 implementation evidence; not original PDF or building verification.

- [MASTER_LITERATURE_INDEX.csv](MASTER_LITERATURE_INDEX.csv) — searchable bibliography; DOI, authors, journal, publication date, PDF availability, citation count and provenance.
- [CITATION_AND_PDF_POLICY.md](CITATION_AND_PDF_POLICY.md) — how citation counts and PDF permissions are recorded.
- [UPLOAD_INVENTORY.md](UPLOAD_INVENTORY.md) — the five papers uploaded in this conversation, exact metadata and SHA256 storage requirements.
- [UPLOAD_INVENTORY_20261114.md](UPLOAD_INVENTORY_20261114.md) — 20 uploaded PDF filenames, 15 distinct works by publication identity (not by SHA), stable U01–U15 ↔ L-series crosswalk, rights and provenance.
- [DVORKIN_BATHE_1984_SHELL_BENCHMARKS.md](DVORKIN_BATHE_1984_SHELL_BENCHMARKS.md) — verified original 1984 four-node-shell paper: figures, numerical benchmark values and reproducible ShellMITC4 tests.
- [UPLOADED_PDF_TO_ENGINEERING_GATES_20261114.md](UPLOADED_PDF_TO_ENGINEERING_GATES_20261114.md) — paper-to-test map covering support reactions, shell transfer, outriggers, walls/NLTHA and software governance.
- [../REVIEW_MAIN/04_MODAL/20261114_ULS_40_MODE_MODAL_LITERATURE_REVIEW.md](../REVIEW_MAIN/04_MODAL/20261114_ULS_40_MODE_MODAL_LITERATURE_REVIEW.md) — 40-mode mass participation findings and mode-shape validation limitations.
- [TOPICAL_READING_GUIDE.md](TOPICAL_READING_GUIDE.md) — staged reading pathway for thesis modelling.
- [NLTHA_LITERATURE_USE_MAP.md](NLTHA_LITERATURE_USE_MAP.md) / [.csv](NLTHA_LITERATURE_USE_MAP.csv) — generated map of which source each NLTHA module cites, with module coverage and the sources cited in code but missing from the master index. Regenerate with `python tools/audit_nltha_literature_use.py`; a test fails when it is stale.
- [NLTHA_SOURCE_KEYS.csv](NLTHA_SOURCE_KEYS.csv) — how each `[REF ...]` tag in `components/nonlinear_time_history/` resolves to a source, plus the full citation of every source that is not in the master index (Newmark 1959, Chopra, Uang & Bertero 1990, Zareian & Medina 2010, Christopoulos & Filiatrault 2006, LATBSDC 2020, Carreño 2020).
- [CODE_CITATION_OCCURRENCES.csv](CODE_CITATION_OCCURRENCES.csv) / [CODE_CITATION_SCAN_SCOPE.json](CODE_CITATION_SCAN_SCOPE.json) — DOI and URL scan of the whole repository; `../docs/validation/LITERATURE_CODE_MAP.md` maps R01-R13 and L-IDs to code and tests.
- [Components/VERIFIED_SOURCE_VALUES.md](Components/VERIFIED_SOURCE_VALUES.md) / [.csv](Components/VERIFIED_SOURCE_VALUES.csv) — generated register of every value in `components/sections/verified_source_values.py` (source, locator, unit, and whether the model consumer matches, differs by a documented source conflict, or does not apply it).
- [Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.md](Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.md) — generated per-component parameter register (fiber sections, walls, FVD, BRB, braces) with source and status.
- [Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md](Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md) — generated concrete parameter register (rows C01-C16) with source and status.
- [DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md](DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md) — device, BRB and outrigger papers with the values taken from each.
- [../engineering/rules/LITERATURE_VALUES_AND_NLTHA.md](../engineering/rules/LITERATURE_VALUES_AND_NLTHA.md) — the rules that keep these values single-source and callable from any module.
- [FREE_PDF_LINKS.md](FREE_PDF_LINKS.md) — verified open publisher landing pages and institutional source routes.
- **Private local PDF bundle:** user-supplied PDFs are kept out of the public GitHub repo pending explicit redistribution permission or confirmed public license. The included files remain available privately in the downloadable literature ZIP delivered in chat, not through GitHub.

## Rules

1. Use DOI as canonical identity; never invent missing DOI, date or citation count. Unknown entries are deliberately blank or marked pending.
2. Cite publication date separately from received/accepted dates. `2026-09-14 accepted` is NOT a claimed publication date.
3. `Citation_count` is a snapshot from an identified source, not a permanent numerical property and not a quality ranking. Do not mix Web of Science, Scopus, Google Scholar, Crossref, OpenAlex counts.
4. A user-uploaded PDF does NOT imply Creative Commons or permission to upload it to a public GitHub repository.
5. Record DOI, publisher URL, institutional author PDF if legally hosted, open-access license, checked-on date, checksum, applicable figures/tables, assumptions and transfer restrictions.
6. Papers for low- to medium-rise buildings or alternative dampers are background only; do not use them to validate the 25-storey asymmetric FVD model.
7. Do not mark a paper as `PROJECT_VERIFIED` simply because its parameter or formulation was imported.

## Maintenance

Add new works by unique DOI; preserve existing stable IDs. On each citation refresh store *source, UTC retrieval date, count, and methodology*. Keep the catalog useful offline: URLs are references; private PDFs must not be silently pushed. See [existing curated source registry](../docs/00_RESEARCH_REFERENCES.md) for R01–R13 linkage.

The curated master catalog includes **103 indexed records** (L001-L103) as of 2026-12-03; the 2026-12-02 intake added L092 (Akcelyan et al. 2018 FVD tests), L093 (OpenSees and developer element documentation) and L094 (Kolozvari et al. 2019 wall calibration). L095 is the flat-plate outrigger study; L096–L098 add limited confinement and two wall-response studies (DOI/title rechecked 2026-12-03). Existing L086–L088 remain unchanged; the older PR's conflicting identifiers were remapped before integration. The circular-tube brace surrogate (L049/R09) follows the 2026-11-14 literature intake. Reading evidence is recorded in `PDF_inventory`, `Thesis_relevance`, and `PDF_access_and_license`; the generated [remaining verification list](REMAINING_VERIFICATION_LIST.md) retains complete author, title and applicability text. The 2026-12-03 snapshot has 73 pending records under the existing reading-evidence classifier. L099–L103 include the Murugesan thesis, NIST sensitivity report, fib Model Code 2010 final draft and two Model Code 2020 overview records; these partial or contextual sources remain pending. The automated source audit reports DOIs outside the curated catalog separately. Incomplete bibliographic fields remain open for verification.

## Classification folders

- [FVD](FVD/README.md) — Maxwell dampers, viscous dampers, damper placement, connections
- [BRB](BRB/README.md) — brace hysteresis, buckling restraint, fatigue
- [Shear Wall](Shear_Wall/README.md) — FSAM, SFI-MVLEM-3D, E-SFI, openings
- [Outrigger](Outrigger/README.md) — conventional, damped, belt/cap truss and position optimization
- [Reinforcing Steel](Reinforcing_Steel/README.md) — Steel02/SteelMPF, cyclic sensitivity, calibration
- [Concrete](Concrete/README.md) — Concrete01/02/CM, confinement and experiments
- [Ground Motions](Ground_Motions/README.md) — accelerograms, spectral matching, bidirectional histories
- [Codes and Standards](Codes_Standards/README.md) — NBC 105 and other standards
- [OpenSees Methods](OpenSees_Methods/README.md) — element formulation and numerical implementation
- [Material Calibration](Material_Calibration/README.md) — parameter uncertainty and benchmark reproduction

## Actual repository-source citation audit

- [Code citation occurrences](CODE_CITATION_OCCURRENCES.csv) — generated reference, category, source filename, **line number**, and matched curated ID where available. The inventory omits copy-level file details and private collaboration-session links.
- [Uncatalogued DOIs](UNCATALOGUED_DOIS.csv) — source-discovered DOIs not yet matched to an individually verified master record; these require bibliographic review
- [Scan coverage](CODE_CITATION_SCAN_SCOPE.json) — actual counts, scope and exclusions
- [Offline scanner](tools/audit_source_citations.py) — run from Python 3.12 with no third-party dependencies
- [Automated workflow](../.github/workflows/literature-citation-audit.yml) — scans active tracked code and research text on relevant `main` pushes and publishes generated text indexes as a review artifact. A reviewed pull request can integrate any changes.

Each classification folder contains both the curated human-facing README and an automatically generated CODE_REFERENCES.md with code locations. This automated scan catches DOI/URL literal citations; full author-year references, incomplete/malformed DOI strings, inaccessible content and paper citations embedded only in figures still require manual review.

## Two new papers attached 2026-11-12

- **L029** Naseri, Amini and Kazemi (2024), DOI 10.1007/s41062-024-01574-7, is classified under FVD and Outrigger. Uploaded copy is an **author proof**, not verified final typeset journal version or a license for redistribution.
- **L030** Rouhani, Aghayari and Mousavi (2024), DOI 10.1016/j.engstruct.2024.118927, is classified under FVD. The uploaded tackle-damper PDF could not be parsed due to structural PDF errors; bibliographic identity is verified through publisher, but local PDF quality is flagged.

The uploaded papers remain in a **private chat ZIP**, not the public repository. See [upload inventory](UPLOAD_INVENTORY.md).

## Current audit summary (2026-11-12)

The GitHub Actions scanner completed an active-text scan of **844 tracked source files**, discovered **285 distinct DOI/URL strings** and generated **2,092 category-expanded source locations** without read errors. The original resulting list contained **44 unregistered DOI strings**; a subsequent six-source publisher-verification pass matched several of those, and later scan output is authoritative for remaining count. This is an **inventory**, not a complete bibliometric verification: plain author-year mentions are not captured unless accompanied by DOI/URL.

[Open GitHub Actions execution evidence](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/workflows/literature-citation-audit.yml).

## November 14, 2026 — 19 PDF intake and modal source audit

- [Original uploaded PDF inventory](UPLOAD_INVENTORY_20261114.md) — **19 filenames / 14 bibliographic works**, verified opening pages, publisher/DOI links, duplicate candidates and license/access restrictions; exact SHA256 not yet computed in GitHub.
- [PDF-to-engineering-gate crosswalk](UPLOADED_PDF_TO_ENGINEERING_GATES_20261114.md) — each new reference mapped to support reactions, ShellMITC4 load path, outrigger pinned joints, RC wall NLTHA, reproducibility and current 40-mode ULS audit.
- [Private offline PDF SHA256 audit](tools/audit_private_pdf_uploads.py) — hash original files **locally** without moving, deleting or publishing them. This is independent of the existing 36-work bibliography; merge bibliographic identities with existing master index carefully, not by generating duplicate works with conflicting IDs.
- [ULS modal screenshot-based review](../REVIEW_MAIN/04_MODAL/20261114_ULS_40_MODE_MODAL_LITERATURE_REVIEW.md) — 40 modes, UX 91.245%, UY 90.775%, Rayleigh X/Y period fields and verification still needed.

**Private local audit command** (run from the repository root after copying original PDFs into a private directory):

```powershell
python LITERATURE/tools/audit_private_pdf_uploads.py "D:/Thesis/PRIVATE_LITERATURE_PDFS" --output "D:/Thesis/PRIVATE_LITERATURE_AUDIT/pdf_sha256_manifest.json"
```

The audit writes `pdf_sha256_manifest.json` atomically at the selected destination. Its existing `THESIS_PRIVATE_PDF_SHA256_AUDIT_V1` schema includes the local source folder, file names, byte sizes, SHA-256 digests, PDF signature checks and groups of identical files. The audit skips linked entries and refuses report paths that alias an inventoried PDF. If a selected file changes during its read, the audit exits without publishing a new manifest.

Keep the manifest and source PDFs in private storage. Use the digest for byte identity and review the title, DOI and edition for publication identity. A PDF signature check only covers the opening bytes. [Citation and PDF policy](CITATION_AND_PDF_POLICY.md)

- [NLTHA readiness reference map (2026-11-28)](../docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md): 16 readiness checks mapped to NBC 105:2025 clauses and the indexed uploads.

## Citing literature in NLTHA code

Every module in `components/nonlinear_time_history/` carries a module-docstring tag. Use `[REF <source>; <source> (what it supports)]`, or `[REF none: reason]` when no literature underlies the logic. Name a source by master-index ID (`L045`), register ID (`R01`), or the author-year key listed in `NLTHA_SOURCE_KEYS.csv`. A new source needs a row in that file first; `tests/test_nltha_literature_use_map.py` fails on an unresolved tag, a missing module tag or a stale map. A tag records where a source is used; it does not validate the model.

### Citation scanner performance

The scanner compiles its fixed category patterns once, then classifies each cited source line once rather than once for every distinct reference on that line. DOI extraction, canonicalization, ordering, category expansion, unmatched-reference accounting, context length and output formats are unchanged. The focused regression tests compare category matching to the previous regular-expression method and verify complete occurrence rows for a multi-reference line. This is an algorithmic reduction in repeated matching; no elapsed-time speedup is claimed before benchmark execution. Source: `LITERATURE/tools/audit_source_citations.py`; test: `tests/test_source_citation_categories.py`. The scanner does not certify full-text reading or parameter validity.

- [DOI intake review, 2026-12-03](DOI_INTAKE_REVIEW_20261203.md) — four verified bibliographic identities, production source cross-references and explicit pending full-text/parameter verification; not yet allocated new master IDs.

## Source integration workflow

Use `python tools/audit_literature_code_map.py --integration-json` after `python tools/build_verified_values_register.py --check` for coverage of **every master-index source**, including sources without numerical rows. The audit distinguishes recorded numerical evidence from citations and does not treat reading, runtime access or a zero-row source as engineering acceptance or failure. For completed M0–M6 cases, the optional `--literature-context` flag on `33_COMPARE_OUTRIGGERS.py` includes the published benchmark context without replacing project metrics. See [the stage guide](../docs/programs/27_M0_M6_OUTRIGGER_COMPARISON.md). No new registry or material defaults.

## Full source inventory review

`python tools/audit_literature_code_map.py --inventory-json` joins all master entries, recorded reading status, citation and numerical coverage without introducing a competing registry. Record actual original-file identity and reading scope before updating the canonical index. Methodology-only papers need not supply numerical constants. See [inventory review](20261205_FULL_INVENTORY_REVIEW.md).

Use `python tools/audit_literature_code_map.py --project "D:/Thesis/PrivateExport"` to save that joined inventory as a new project diagnostics run. Open `LITERATURE_COVERAGE.csv` in Excel to filter by master source ID, recorded reading status, citation status and numerical evidence counts. See the [audit guide](../docs/source/tools/audit_literature_code_map.py.md) for the reports and their verification scope.

The inventory JSON also reconciles `UPLOADED_PDF_INVENTORY_20261203.csv` file-by-file when available, reporting unmapped entries and short-hash group conflicts without promoting candidate IDs or claiming original PDF identity. Use the resulting rows as the original-source verification queue; do not infer a full-text review or engineering acceptance from a mapped filename.

### Recorded reading evidence — 2026-12-05

The pinned 105-entry index (including L105 NBC 105:2025) contains 25 prose full-text assertions, 20 inherited/structured reading markers, 55 entries pending without full-read evidence and five pending scope-only. These are catalog classifications, not independently established full-text reads. The generated 60-entry pending list retains exactly the existing IDs and order. The classifier excludes known immediate negation and table/equation locators; it is not a natural-language proof of reading. No model values or engineering gates are changed. See [classifier guide](../docs/source/tools/build_remaining_literature_list.py.md).

Elsevier/ScienceDirect reading list (26 papers, priority, read status, code usage, DOI links): [ELSEVIER_READING_LIST.html](ELSEVIER_READING_LIST.html) (searchable), [CSV](ELSEVIER_READING_LIST.csv), built by `tools/build_elsevier_reading_list.py` ([guide](../docs/source/tools/build_elsevier_reading_list.py.md)); an Excel copy is made with `--xlsx`.

Plain-text paper digests readable by any assistant or person (Claude, Codex, ChatGPT, Gemini, DeepSeek and others): [PAPER_DIGESTS](PAPER_DIGESTS/README.md), with a machine-readable [CSV](PAPER_DIGESTS/INDEX.csv) and [JSON](PAPER_DIGESTS/INDEX.json) index built by `tools/build_paper_digest_index.py` ([guide](../docs/source/tools/build_paper_digest_index.py.md)).

[The 26 supplied papers](CHS457_EVIDENCE.csv) are indexed by DOI or proceedings number, file digest and project application. See [the linked reviews](../VIVA/14_EVIDENCE.md) and [remaining priority paper](PAPERS_STILL_NEEDED.md).
