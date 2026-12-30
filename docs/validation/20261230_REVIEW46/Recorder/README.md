# Column actions for isolated M5 A/B diagnostics

This opt-in module does not register a solver callback or launch a run. It is for a fresh, independently bound A/B worker. It leaves Study42, both paused dispatchers and every existing run unchanged. No historical missing moment tuples can be recovered from this addition.

## Integrate at the signed cut boundary

Use a new, inspected runner with verified input, model, motion, frame, design, header and recorder source digests. The existing signed cut identity rules still apply. A new family needs its own matching identity validation before analysis. Preserve all existing admission limits, gates and solver settings.

Within the future solver gate, declare `pm = None` before defining the existing `sample_pier` closure. Add `pm` to its nonlocal declaration. Keep the original preflight, postprocessing and truth checks. The new lines appear alongside the existing capture in this excerpt.

```python
if recorder is None:
    recorder = stack.enter_context(step_cuts.Recorder(folder / "SignedCuts", job, inputs, obj))
    pm = stack.enter_context(pmm_steps.Recorder(folder / "ColumnPMM", job, inputs, obj))
result = native(obj, t, shared=shared)
recorder.capture(t, shared)
pm.capture(t, recorder)
return result
```

After the entire context stack exits cleanly, pin `pm.receipt_sha256` in the separate attempt record alongside the signed cut receipt. Only after the ordinary run checks, including the independent signed cut verification, use the elapsed clock from the completed BaseShear_RoofDisplacement file and the external receipt digest. Add the returned proof to the new Finished record. Abort completion on any exception.

```python
proof = pmm_steps.verify(folder / "ColumnPMM", job, inputs, clock, external_pmm_digest)
```

## Readback

Given a completed, externally verified trial, import the sibling Columns/pmm46.py in the offline process only. From the repository root with the two module directories available on the import path:

```python
import pmm_steps, pmm46
rows = list(pmm_steps.screen(folder / "ColumnPMM", job, inputs, clock, external_pmm_digest, pmm46))
```

There are 900 end summaries, each giving peak finite PMM and the signed concurrent tuple, above-one, outside-domain and unresolved counts. Empty capacity coverage leaves the governing value unset. PMM compares forces with the project factored section curve for the actual assigned symmetric square M45/Fe550 bars. It does not assess deformation acceptance. Use `pmm_steps.replay` for the proof, the ordered (tag, member, storey, section ID) mapping and the read-only signed array of shape (states, 450, 6). Retain all original sources for replay.

## Storage and checks

One row contains elapsed time, then 450 localForce tuples in solver tag order. Each tuple uses zero-based positions 0, 4, 5, 6, 10, 11 as N, My, Mz at I and J in kN and kNm. Compression is N_I and −N_J. Keep both moments signed. All numbers are little-endian float64. Each accepted state adds 450 local element queries and 21,608 bytes, about 65.14 MiB for 3,161 states before compression. Reserve space for additional bisections. No secondary solver, recorder process or additional polling is needed.

During capture each row must follow the matching signed sample, starting at the gravity state at zero and ending at the prescribed window duration. The receipt identifies the job, axis, start time, tag and end-node roster, design, model, inputs and payload digest. A capture receipt alone is insufficient. Readback also checks every elapsed time and axial force, eligible sampled moments, both terminal end triples, full recorder coverage and the diagnostic completion gate.

From the repository root run the following.

```powershell
& D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 ../outputs/Study46/Recorder/test_pmm_steps.py -v
```

Synthetic YX tests exercise both ends at all 450 tags, baseline, adaptive steps, final forces, PMM replay and rejection of truncated or invalid data. An additional read-only test checks the roster against the completed L5R40 M5 Kocaeli XY files if available. No A/B solver run or measured runtime overhead is represented here.

