# Exact-output performance passes, 2026-12-02

The measured baseline is Git commit `6aa882a08c9fab8a9a48729a10e53c87044e7fec`. Windows, CPython 3.12.14 and NumPy 2.5.3 ran the imported working-tree code against the baseline Git source. The benchmark record includes the Intel processor identifier, seven timing samples per implementation, candidate source and fixture SHA-256 values, output SHA-256 values, and Python allocation peaks. The fixtures are synthetic. EDB and source workbook fingerprints are unavailable for this pass. [Raw measurements](../../../engineering/agent_edits/2026-12-02/exact-data-path-performance.json) · [Reproduction commands](../../source/tools/benchmark_exact_data_paths.py.md)

## Pass 1 · Playback and validation

The profile located repeated floor-channel parsing in `floor_snapshot` and repeated finiteness checks and hashing in `audit_beam_force_shards`. Playback now parses translations and rotation once per referenced floor and sample. It retains lazy field access, default rotation, the 1e−7 m floor boundary, ordered output, and the original small-rotation interpolation. The beam audit checks each converted force value for finiteness during parsing, counts invalid duplicates, and computes the value fingerprint only for rows used in the cross-shard comparison. Cross-shard conflict detection retains the existing floating-point representations and 64-bit fingerprints. [Playback source guide](../../source/components/ui/history_inspection.py.md) · [Beam audit source guide](../../source/components/validation/etabs_beam_force_shards.py.md)

## Pass 2 · File provenance

The shared SHA-256 helper reads an 8 KiB prefix and streams any remaining bytes through the standard library's reusable buffer. The same byte-level digest is computed at the existing checkpoints, with independent reads wherever callers recheck source identity. Existing delegated callers across gravity, ESM, inputs, readiness, UI and validation inherit the change. Direct callers now use the same helper for model selection, input autofill, the saved Rayleigh gate, gravity source reconciliation, generated modal evidence, MRSM source checks, NLTHA quality and playback geometry identity. [Shared hashing source guide](../../source/components/shared/file_hashing.py.md)

| Operation | Base median | Updated median | Base → updated peak Python allocations |
| --- | ---: | ---: | ---: |
| Rigid-floor reconstruction, 11,097 nodes | 36.828 ms | 10.194 ms | 2,541,016 → 2,545,864 B |
| Beam-force audit, 45,000 unique rows | 275.471 ms | 222.302 ms | 10,744,408 → 10,744,368 B |
| Beam-force audit, 50,001 overlapping rows | 301.715 ms | 242.467 ms | 10,861,296 → 10,861,256 B |
| SHA-256, 32 MiB, previous streaming helper | 23.678 ms | 17.719 ms | 2,106,644 → 280,144 B |
| SHA-256, 32 MiB, whole-file read | 23.000 ms | 17.719 ms | 33,563,098 → 280,144 B |
| SHA-256, 4 KiB, whole-file read | 0.079 ms | 0.082 ms | 12,762 → 17,347 B |

On the 4 KiB fixture the previous streaming helper took 0.416 ms and peaked at 1,062,136 B. The prefix keeps small-file timing close to a whole-file read. Each benchmark enforced identical serialized outputs. The allocation measurements exclude fixture construction and cover Python allocations. Solver settings, sample duration, precision, load cases, and archived evidence are preserved.

## Scope for repeat passes

| Area | Evidence from this pass | Same-source timing still needed |
| --- | --- | --- |
| Inputs and ETABS conversion | Shared fingerprints, input autofill and saved Rayleigh input checks | Native COM extraction, workbook parsing and export |
| Model and sections | Active model fingerprinting | Assembly, mesh, section mapping and native rebuild |
| Gravity | Source and proof digests | Native 1.0D + 1.0L solve and 32-support reconciliation |
| Equivalent static and NBC 105 | Shared provenance helper used by ESM evidence | ULS/SLS calculation and output paths |
| Modal and MRSM | Modal evidence and MRSM source digests | Native eigensolve, response recovery and workbook export |
| Linear and nonlinear time history | Playback reconstruction and NLTHA source fingerprints | Same-record XY/YX solver steps, response recovery and writer timing |
| Shared utilities, UI and validation | SHA-256, floor reconstruction and beam-force audit measurements | End-to-end Tk rendering and native export parsing |

Repeat the benchmark against a trusted base after each candidate change. Record exact outputs, warm and cold results where relevant, median time, and peak memory at the operation boundary. For native passes also record model and motion fingerprints, limit state, orientation, solver settings and complete response channels. Keep full gravity, NBC Table 5-1 seismic weight, and P-Delta purposes distinct. The current physical basis remains 32 supports and 44 wall mesh points. Native project ETABS and full-history equivalence remain open. [Engineering acceptance gates](../../00_THESIS_ACCEPTANCE_GATES.md)

## Comments and citations

Use an imperative docstring summary and applicable Args, Returns, Raises, Units, References and Limitations sections when updating maintained code. Cite the owning source guide for software behavior and the canonical research source or verified clause for engineering rules. Three legacy history-viewer symbols now cite their source guide. The frozen reference-tag queue fell from 293 to 290 entries. [Citation convention](../../REF_TAG_CONVENTION.md)

Editor: OpenAI Codex. Repository model identifier: unknown. Changes are limited to software data paths, the synthetic benchmark, documented sources, and regression evidence.
