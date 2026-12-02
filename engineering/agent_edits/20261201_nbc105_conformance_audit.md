# NBC 105:2025 conformance audit and two small additions, 2026-12-01

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported, see commit trailer).

Base: `main` 48f6248, clean worktree. Preflight emitted before editing: 32 physical supports, 44 mesh points, gravity 1.0D+1.0L, NBC Table 5-1 seismic weight; source EDB/workbook SHA UNAVAILABLE.

Files: added `docs/nbc105/STATUS_REGISTER_20261201.md`, `components/sections/mander_confinement.py` (+ guide, index row, registry row), `tests/test_native_device_laws_20261201.py`, `tests/test_mander_confinement.py`; repaired one docstring in `components/nbc105/clause_04_seismic_hazard.py` (no behaviour change). No solver, support, load, mass, spectrum value or source model change.

Actually inspected: `AGENTS.md`, the physical-model contract, the canonical read-first skill, `CORE_RULES.md`, the NBC105 status/coverage docs, Clause 4, 6, 8, 9 modules, `components/sections/devices.py`, the frame-material builder header and defaults. Not inspected line by line: the other `components/nbc105` clauses, MRSM/LTHA/NLTHA runners, the wall/FSAM path, the GUIs.

Evidence run: baseline full suite 2356 passed / 90 skipped / 4 failed (all four container artefacts: missing `PIL.ImageTk`, shallow clone); Ch(T) parity across four implementations (0 mismatches); native FVD, Cd-conversion and BRB Steel02 checks; Mander hand-value tests. Public sources consulted: NBC 105:2020 text (Table 5-1 factors, ULS/SLS coefficients, k rule, K-form spectrum of the previous edition) and one published NBC 105:2025 study (Soil D spectrum shape). The official 2025 PDF was not available.

Not established: native ETABS/OpenSees acceptance, per-support equivalence, NBC certification, device or wall calibration, confinement applied to the project sections.

## Addendum: official PDF re-read

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported). The user supplied the official NBC 105:2025 PDF. Extracted text with pdftotext and compared Table 4-1, Eq. 4.1(2), Table 5-1, Table 6-1, sections 5.1-5.2, 6.1-6.3, 8.1.3, 9.3.2 and 9.3.3 with the code constants: all match. One interpretation difference recorded (pair scale factor stricter than printed text). Documentation only; no code change. Not re-read: Table 5-2, Tables 10-1 to 10-3, 3.2.1, 7.5, annexes. PDF text extraction of equation glyphs is partly garbled; table values were read from clean text rows.

## Addendum 2: literature confinement route

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported). Added `rc_column_confinement_requirement` to `components/nbc105/annex_a_rc_detailing.py`, `column_confinement_from_detailing` to `components/sections/mander_confinement.py`, `tools/build_literature_confinement_register.py`, three test files, the generated register under `docs/validation/`, and registry/guide updates. The register uses the EXISTING column bar-layout templates plus explicit code/literature assumptions; no ETABS drawing or measured reinforcement; status CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED. Nothing is wired into the NLTHA baseline. Corrected the status register's pair-scale note: matched SeismoMatch records are already rejected for any extra scale other than 1.0 by `components/inputs/records.py`. Annex A equation coefficients were verified on the rendered printed page. Not done: published FVD stiffness and BRB parameter sets (web fetch for the cited papers was not approved).

## Addendum 3: literature device register (2026-12-02)

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported). Added `docs/validation/20261202_LITERATURE_DEVICE_REGISTER.{md,json}` and `tests/test_literature_device_register.py`, transcribing FVD Table 4 (Korkmaz & Kirçil 2026) and BRB Steel02 Table 5 plus specimen results (Guerrero Bobadilla et al. 2025) from the user-supplied PDFs, and noting the ETABS-only BRB parameters of Inam & Dindar (2025). Updated the device notes in the status register. Gate: SOURCE_CHECKED only; nothing wired into a model; no calibration or validation claimed.

## Addendum 4: literature catalog and BRB cumulative ductility (2026-12-02)

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported). From eight user-supplied PDFs (three were identical re-uploads): added master index rows L054-L052 (Aguaguiña et al. 2019 and 2020, Uriz & Mahin 2008, Hope et al. 2025, İnam & Dindar 2025, Kaveh & Zakian 2014) with DOIs taken from the PDF headers (PEER 2008/08 has none); added `LITERATURE/DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md` with per-paper use cases and transfer restrictions; extended the device register (Hope Table 3 with a unit warning, PEER Steel02 line labelled as an HSS brace, Aguaguiña scope); added `brb_cumulative_ductility_from_hysteresis` (Guerrero Eq. 5) with a hand-valued test; regenerated the literature code map. Findings: the Aguaguiña papers calibrate Steel02 per specimen but do not tabulate the parameters; the repo BRB card's R0/cR1/cR2 match PEER 2008/08 but its a1-a4, b and fy have no source in this set. No material card or model was changed. Gate: SOURCE_CHECKED only.

## Addendum 5: switchable confined column core (2026-12-02)

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported). Added `components/sections/column_confinement_option.py`, wired it into `define_building_materials` (`research_building_materials.py`) and the config bridge in `building_exploratory.py`, moved the assumptions and detailing helper out of `tools/build_literature_confinement_register.py` into the module, and added `tools/build_column_confinement_case_pair.py` with `docs/validation/20261202_COLUMN_CONFINEMENT_CASE_PAIR.{md,json}`, `tests/test_column_confinement_option.py` (12 tests, real OpenSeesPy end to end), a docs/source guide, README, index and registry rows. Default is `UNCONFINED`; existing behaviour is unchanged unless the switch is set. Clause basis: Mander et al. (1988) for the law; NBC 105:2025 §9.3.1.1 and Annex A §4.3 for why a confined core is justified. Verified: targeted tests and the full suite (only the 3 known PIL.ImageTk subtests fail). Unverified: no Windows or native run of either case; real column reinforcement not available; the templates fail Annex A §4.2.2. Engineering validation stage: SOURCE_CHECKED (inputs only).
