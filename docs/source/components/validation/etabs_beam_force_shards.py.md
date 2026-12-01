# ETABS beam-force shard audit

**Canonical source:** [`components/validation/etabs_beam_force_shards.py`](../../../../components/validation/etabs_beam_force_shards.py)
**Run it with:** [`tools/audit_beam_force_shards.py`](../../tools/audit_beam_force_shards.py.md)
**Evidence:** [`docs/validation/20261128_ETABS_BEAM_FORCE_SHARDS_AUDIT.md`](../../../validation/20261128_ETABS_BEAM_FORCE_SHARDS_AUDIT.md)

Excel holds at most 1,048,576 rows, so the `Element Forces - Beams` table arrives as several workbooks. `audit_beam_force_shards(shards, frame_elements=None)` takes ordered `(name, rows)` shards of dict rows and reports:

* per-shard row count and whether the sheet stops at the Excel limit (data rows + 3 header rows);
* the union: unique rows (key = element + case + step type + step number + station), elements, case/step keys, stations per element;
* rows repeated in a later shard and whether their six force values (P, V2, V3, T, M2, M3) agree bit for bit;
* whether every element has every case/step at every station (a cut that no shard recovered is an error);
* optionally, whether each beam element exists on the same story in `Objects and Elements - Frames`.

Only 64-bit key and value hashes are kept in memory, so million-row shards stream. Result is `REFERENCE_ONLY_NOT_ENGINEERING_ACCEPTANCE`: complete shards say nothing about whether the forces match an OpenSees run.

## 2026-12-02 · Validate each force while parsing

Count each row with missing or nonfinite force values once, including duplicate rows. A duplicate inside one shard needs only its key fingerprint to determine the finding. Generate the value fingerprint for the first occurrence within each shard to preserve cross-shard equality checks, including signed zero and the six-value order. Historical Windows synthetic benchmark from draft PR #373: 45,000 unique rows 275.471 to 222.302 ms; 50,001 overlapping rows 301.715 to 242.467 ms. Exact serialized outputs matched in that run; fresh isolated branch CI and same-source timing pending. See `engineering/agent_edits/2026-12-03/beam-audit-isolation.json`.


## 2026-12-01 — observed case-step coverage index

The incomplete-grid check previously scanned the Cartesian product of every beam element and global case-step key after traversing all observed cells. Each unique observed cell now contributes one coverage count per element while retaining the existing station-count check. Because all observed cells belong to the global case-step set, equal cardinality proves complete observed case-step coverage. Complexity changes from O(observed cells + elements × case steps) to O(observed cells + elements), excluding the unchanged sort. No key/value hashing, force arithmetic, station identity, deduplication, findings, source workbook or acceptance status changes. The temporary coverage counter adds O(elements) memory.

Local Python 3.13.5 benchmark of manually transcribed old and new completeness kernels only: 750 elements, 281 integer case-step labels, 210,750 dense cells: median 38.715 → 32.226 ms (1.20×). Sparse synthetic fixture: 750 elements, 2,810 global labels, 30,000 observed cells: 119.872 → 4.871 ms (24.61×). Five timing pairs per fixture, exact sorted lists on every pair; both timed fixtures deliberately contain incomplete elements. 200 additional randomized comparisons plus a complete-except-two dense grid reproduced the original result. Separate tracemalloc measurement on the latter: 1,064 → 61,232 bytes peak Python allocations excluding prebuilt inputs; not RSS. This is not full workbook scan speed or a reread of the actual three workbooks. Historical pinned workbook evidence remains untouched. Raw timings: `engineering/agent_edits/2026-12-01/beam-shard-coverage-index.json`. Production regression added; CI pending.

## 2026-12-06 — malformed force-cell evidence

Reject Boolean values in all six force channels and treat numerical conversion overflow as an invalid row using the existing missing/nonfinite diagnostic. The streaming audit continues and reports `UNION_HAS_ERRORS`; duplicate rows still undergo the same validation. Valid numbers, numeric text, signed zero, fingerprint encoding, station and case keys, counts and historical evidence remain unchanged. Local CPython 3.13.5 replay of the retrieved scalar conversion loop: 8/11 expected outcomes before, 11/11 after; four valid fixtures have exactly identical converted representations. This is an isolated scalar test, not an import or execution of the entire production audit. Production regressions cover all six channels and duplicate/first occurrence, CI pending. No native ETABS workbook reread or measured performance gain.

Follow-up isolated conversion-kernel benchmark (CPython 3.13.5, Linux, 45,000 synthetic rows, six fields, seven alternating runs per variant, materialized test result excluded from neither runtime): baseline / initial validation candidate / float fast-path candidate medians for all-float input 24.276 / 57.293 / 27.051 ms; mixed int/string/float 36.565 / 44.909 / 43.161 ms. The initial candidate timing was variable (earlier separate all-float median 34.951 ms versus baseline 24.230 ms); timings are not a stable full-workbook speedup estimate. The selected exact built-in-float branch avoids redundant conversion and the Boolean check on floats; non-float values retain the corrected handling. All serialized valid outputs matched in every measured run, including signed zero; output SHA256 all-float `0b161a1357d5e71d291d663507cf939848526fa530426c5465628de88d06f5af`, mixed `85cc7631bd6cfe937e92440198323db8b3472166246a20896aee4979614d6a2d`. The selected branch passed all 11 isolated scalar fixtures. This reduces observed overhead relative to the initial correction but does not outperform the original permissive baseline; native/full audit speed and peak memory remain unmeasured.
## 2026-12-01 — docstring and citation pass

Added docstrings to 2 previously undocumented definitions.
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: Private helpers only; shard audit is source data consistency, not ETABS/OpenSees equivalence.
