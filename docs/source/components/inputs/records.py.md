# records.py — source documentation

**Python source:** [components/inputs/records.py](../../../../components/inputs/records.py)
**Git baseline content SHA:** 8698c2cad0904267bd98d37cfcd5dbdbf4610617
**Subsystem:** ETABS/source inputs and earthquake motions
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the inputs implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-29 — shared time-column input integrity

The canonical `_read_peer_text_record` previously extracted number substrings from every line, skipped malformed rows and accepted extra columns; for example `0.005 nan 0.2` became a valid 0.2 acceleration. It also truncated exponent-form DT declarations and could treat numerical header metadata as acceleration data. The time-column branch now parses only after its existing heading, requires exactly two whitespace-separated finite numeric fields per nonblank row, and reports the offending line. DT supports signed scientific notation and must be finite positive. Existing sample order, units, zero-start requirement and time spacing checks are retained; the AT2 body tokenization is unchanged and still requires independent hardening. Two-column CSV/comma formats are not silently inferred; use the documented whitespace export. Local test-driven replay copied the complete retrieved function into an isolated module with real temporary inputs: 5 failed subtests and 1 error before, all 3 methods (5 malformed rows, 1 header/DT case and 2 valid formats) passed after; compilation passed. Production-module regression is submitted to CI. No native ETABS/OpenSees analysis or original waveform inspection performed.

## 2026-11-29 — AT2 body integrity

The non-time-column branch of the canonical reader previously scanned numeric substrings in header and body, omitted invalid text and never compared declared NPTS. Read complete numeric tokens after the DT metadata line; require an integer NPTS for .AT2 and enforce any declared NPTS for other formats. Preserve Fortran D/d notation and allow the explicit benchmark end marker only at the end. Keep the original finite and zero-start analysis gates, time-column implementation, scale and units. Strict body parsing no longer accepts arbitrary trailing notes or undocumented comma-separated tokens. The existing original-waveform lineage audit has a distinct contract (permits nonzero first sample) and is not changed. Retrieved actual benchmark elCentro.at2 (blob 4f1d66dc4943695ffdc95dfa35c73469cfef4858): 1559 finite samples after descriptor, dt .02 s, first .00630 g, last zero, PGA .31882 g. No waveform changed; this source is not directly eligible for the existing zero-start Path policy. Local replay of the complete retrieved shared reader function on temporary files: five failures and one error before; all five test methods passed after; separate D notation and end marker checks and compilation passed. Full-module CI pending. No native building analysis performed.


## 2026-12-01 — bounded motion-header detection

The shared manifest-format detector and matched-waveform scale guard now read only their original 4000/4096 decoded-character windows instead of decoding the entire file and discarding the rest. UTF-8 BOM handling, replacement decoding, universal-newline translation, case conversion, regexes, thresholds and classification remain unchanged for readable files. Both complete parsers remain unchanged; malformed or incomplete waveform bodies are still rejected by full parsing. An I/O failure beyond the header may now be reported at full parsing rather than at classification. No record scaling, units, sample order, source bytes, full-record validation or engineering policy is changed.

Executed local Python 3.13.5 benchmark comparing the original two whole-file-read-and-slice expressions with the replacement bounded reads. Synthetic 14,527,673-byte CRLF waveform-like file, 500,000 lines, seven alternating pairs. Median 56.640 ms to 0.281 ms; exact two-header outputs; traced Python allocation peaks 43,592,426 to 33,882 bytes in separate runs (not process RSS). 120 deterministic random-byte fixtures including BOM and malformed UTF-8 tested five prefix lengths each, all 600 comparisons exact. This is a header-only benchmark on a large synthetic input, not total record processing or native solver timing. Raw timings and fixture construction in `engineering/agent_edits/2026-12-01/bounded-motion-header-read.json`. Production tests in `tests/test_motion_header_bounded_read.py`; CI pending at creation.


## 2026-12-01 — reuse constant time-increment tolerance

Compute the original max(1e-8, dt * 1e-5) once after the declared/inferred dt and initial-time checks, then retain the original adjacent-time subtraction, absolute difference, strict greater-than comparison and first offending sample error. No change to tolerance values, record timing, acceleration parsing, finite checks, AT2 body integrity, zero-start rules, units, scale policy or source file bytes. The same final invalid-dt check remains in place.

Executed local CPython 3.13.5 isolated, manually transcribed time-spacing kernel benchmark: 500,000 synthetic time ordinates i * 0.01 s, seven alternating pairs, median 53.104 to 40.284 ms (1.318×). All runs accepted. An additional 500 seeded kernel differential cases, including irregular steps, signed/zero/invalid dt and nonfinite values, matched the same acceptance outcome or first failing sample index. The parser itself still rejects invalid inputs at its existing earlier/later gates. No full parser, disk IO, memory or native solver performance measured. Raw samples and reproducible fixture: `engineering/agent_edits/2026-12-01/record-increment-tolerance.json`. Production-parser regression adds 200 file-based cases with declared/inferred intervals and an overflow-dt rejection; CI pending at creation.

## 2026-12-04 — registered NLTHA waveform snapshot

The optional `expected_sha256` argument binds `_read_peer_text_record` to the exact bytes it decodes. The shared building runner supplies the verified A/B hashes for registered Soil C runs. The default reader path and original parser rules are used by callers without a pinned source. A same-length record with changed acceleration is rejected before native assembly. The file regression exercises UTF-8 BOM and CRLF sources and verifies that a valid snapshot yields the same numeric samples.

## 2026-12-04 — SeismoMatch acceleration-unit spelling

The shared PEER text reader recognizes `Acc (g)` and other whitespace variations of `Acc(g)` as a declaration of g. The Stage 34 plot uses those values directly as input in g, so equivalent headers produce the same spectrum. The regression checks samples passed into the real spectrum engine through the plotting entry point. Native execution and the project waveform bytes require separate verification.


## 2026-12-05 — Module 24 history-channel input integrity

The shared LTHA/NLTHA input reader rejects duplicate normalized storey names or storey numbers, nonfinite elevations and model-base elevation, and nonfinite computed storey heights. Unique master-node and increasing-height rules remain in force. Valid story ordering, height calculation, waveform bytes, time steps, scales, native recorder query order and solver settings are unchanged. Names are used as history dictionary keys; duplicate labels would otherwise overwrite another floor's channels. Regression uses synthetic AT2 and story CSV files. No physical geometry equivalence or native analysis approval is inferred.
