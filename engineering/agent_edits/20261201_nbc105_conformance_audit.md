# NBC 105:2025 conformance audit and two small additions, 2026-12-01

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported, see commit trailer).

Base: `main` 48f6248, clean worktree. Preflight emitted before editing: 32 physical supports, 44 mesh points, gravity 1.0D+1.0L, NBC Table 5-1 seismic weight; source EDB/workbook SHA UNAVAILABLE.

Files: added `docs/nbc105/STATUS_REGISTER_20261201.md`, `components/sections/mander_confinement.py` (+ guide, index row, registry row), `tests/test_native_device_laws_20261201.py`, `tests/test_mander_confinement.py`; repaired one docstring in `components/nbc105/clause_04_seismic_hazard.py` (no behaviour change). No solver, support, load, mass, spectrum value or source model change.

Actually inspected: `AGENTS.md`, the physical-model contract, the canonical read-first skill, `CORE_RULES.md`, the NBC105 status/coverage docs, Clause 4, 6, 8, 9 modules, `components/sections/devices.py`, the frame-material builder header and defaults. Not inspected line by line: the other `components/nbc105` clauses, MRSM/LTHA/NLTHA runners, the wall/FSAM path, the GUIs.

Evidence run: baseline full suite 2356 passed / 90 skipped / 4 failed (all four container artefacts: missing `PIL.ImageTk`, shallow clone); Ch(T) parity across four implementations (0 mismatches); native FVD, Cd-conversion and BRB Steel02 checks; Mander hand-value tests. Public sources consulted: NBC 105:2020 text (Table 5-1 factors, ULS/SLS coefficients, k rule, K-form spectrum of the previous edition) and one published NBC 105:2025 study (Soil D spectrum shape). The official 2025 PDF was not available.

Not established: native ETABS/OpenSees acceptance, per-support equivalence, NBC certification, device or wall calibration, confinement applied to the project sections.

## Addendum: official PDF re-read

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported). The user supplied the official NBC 105:2025 PDF. Extracted text with pdftotext and compared Table 4-1, Eq. 4.1(2), Table 5-1, Table 6-1, sections 5.1-5.2, 6.1-6.3, 8.1.3, 9.3.2 and 9.3.3 with the code constants: all match. One interpretation difference recorded (pair scale factor stricter than printed text). Documentation only; no code change. Not re-read: Table 5-2, Tables 10-1 to 10-3, 3.2.1, 7.5, annexes. PDF text extraction of equation glyphs is partly garbled; table values were read from clean text rows.
