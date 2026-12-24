# response_recorders.py — source documentation

The reinforcement and report readers share `action_block`. It requires a matching combination label, signed static or nonconcurrent spectrum scope, six finite local components and an unchanged sequence of cut identifiers. A missing, duplicated or reordered end can otherwise assign a valid force to the wrong member.

**Python source:** [components/shared/response_recorders.py](../../../../components/shared/response_recorders.py)
**Git baseline content SHA:** 223f3058d8bcf34145ca51b73c693e49158c3dd8
**Subsystem:** Solver, logging and response numerical utilities
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the shared implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: See subject-specific source citations. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-12-01 — fixed-schema base-shear/roof response export

The standard LTHA and NLTHA runners export synchronized roof/base-shear curves through the same shared writer. The five existing columns are fixed: time (s), roof UX/UY (m), and signed X/Y base shear (kN). The writer now projects each eligible sample into an ordered five-value tuple and writes the explicit CSV header once with `csv.writer`, rather than building per-sample dictionaries, copying the list and rediscovering the same five field names. Keep input order, all eligible samples, UTF-8 BOM, CRLF CSV line endings, default CSV dialect and existing float-to-text representation. Samples without either shear channel are still excluded; malformed selected samples raise before the destination is opened. No change to actual reaction queries, baseline subtraction, numerical summation, or history-completion gate.

Controlled local benchmark: Python 3.13.5 Linux, 50,000 synthetic accepted-history rows, time=i*0.005, X displacement=(-1)**i*i*0.000123456789012345, Y displacement=i*0.00023456789012345, X shear=(-1)**i*i*0.123456789012345, Y shear=i*0.23456789012345; remove Y shear at indices divisible by 997. The complete curve file has 49,949 data rows and 4,198,098 bytes. Seven alternating actual file-write repetitions on a temporary filesystem: median old 0.228625336 s, new 0.151135762 s (1.513x, 33.89% less elapsed). Separate tracemalloc peak: 10,178,939 versus 4,437,908 bytes (56.40% lower); input rows allocated before measurement. Exact entire-file SHA-256 for both: d1887a812baf923a9e6758c6d2b0381dfe820385ba5e6d3777c924b10f8e20f0. This is an isolated CSV export benchmark, not native solver timing. No fsync or durability changes relative to the old writer. Regression tests compare full CSV bytes to the generic writer, check generator input, skipped missing shear channels and preservation of an existing destination on invalid selection. Native full-model and Windows timings remain pending.

All seven previously exempt public symbols now have uniform reference-tagged docstrings. The frozen citation exception list shrinks by precisely those seven; the checker remains unchanged. No change to existing scalar or opt-in vector reaction behavior.


## 2026-12-02 — ordered recorder field union

Use native dictionary update for exact built-in dict rows and the original per-key iteration semantics for other mappings. First-occurrence key order, heterogeneous field coverage, source row order, BOM, CSV dialect, values and empty-input behavior remain unchanged. The accumulator temporarily holds references to row values (no copies or mutations), within a single export only. Inputs are assumed stable during export; custom side-effecting mapping/key implementations are not a supported engineering data source. No solver, record-channel or physical-model policy changes.

Executed local CPython 3.13.5 Linux benchmark of the transcribed original and proposed field-discovery kernels on 10,000 synthetic rows, 126 common fields and 11 sparse additional keys. Seven alternating pairs: median 33.917 → 17.387 ms (1.951×); exact ordered fields on all runs and 200 additional randomized plain-dictionary schemas. Separate tracemalloc peaks 5,408 → 4,440 bytes (excluding inputs). A second executed differential test used 200 mixed plain dict, UserDict and reversed-iteration dict-subclass fixtures and compared complete UTF-8-BOM CSV bytes in memory using the same csv.DictWriter. All 200 matched, including empty individual mappings, missing fields, signed zeros, quoted and multiline values. Production regression uses actual file writes. No end-to-end CSV timing, native solver timing or native engineering verification claimed. Raw samples and fixture: `engineering/agent_edits/2026-12-02/recorder-field-union.json`. Tests: `tests/test_recorder_field_union.py`; CI pending at creation.


### Prepared member response

prepare_member_sampler owns a case-local original axis and gravity baseline; selected_member_response delegates to it for compatibility. The exploratory NLTHA runner creates one callable per tracked member and reuses the existing prepared device sampler. Every live nodeDisp and localForce/axialForce query, arithmetic order and force fallback is retained. Geometry is immutable during the case; recreate after rebuild. The regression checks exact response mappings and native query sequence, with original coordinate lookups occurring only at preparation. This reduces Python setup overhead, not the native sparse solve cost.

## 2026-12-06 — unique support identity at the recorder boundary

Baseline `b972d5c19b82bd30e51a02f14fa5053a0bc1460a`, source blob `6d4951e24c73f09b6a597da2155f09d613416213`. The shared `support_resultants` previously summed duplicate node tags more than once, including mixed string/integer aliases of the same tag. Reject duplicate converted tags before `ops.reactions()` for both scalar and opt-in vector recovery. Do not silently deduplicate, reorder, change signs or alter the actual 32/76/97 support selection. Standard LTHA, reviewed NLTHA and exploratory NLTHA use this owner directly and through `append_base_shear`. No native source identities were available and no structural or load model was changed. The six reported quantities remain sums of the selected nodal reaction components; a common-origin physical foundation cut is a separate verification.

Executed isolated local Python replay of the transcribed `support_resultants` function and constants: two test methods, six failing duplicate subcases on baseline, two methods/eight subcases passed after correction, isolated compilation passed. The committed test blob matches the executed test file. Reproduce against the full source with `python -m unittest discover -s tests -p test_support_reaction_identity.py -v`. Valid support order, six-component outputs and query counts were checked with mocked commands. Full-module and native verification remain pending at preparation. No performance improvement measured or claimed.
