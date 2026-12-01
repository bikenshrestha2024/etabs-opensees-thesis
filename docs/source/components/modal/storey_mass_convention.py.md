# storey_mass_convention.py: selectable storey seismic-weight allocation

**Implementation:** [storey_mass_convention.py](../../../../components/modal/storey_mass_convention.py) (`validate_convention`, `storey_shares`). Used by `assembly.prepare_complete_export` (storey ledger `NBC105_ESM_Story_Weights_Assembled_V118.csv`) and by [rayleigh_mass_audit.py](rayleigh_mass_audit.py.md).

**Status:** opt-in bookkeeping convention. It changes only the storey weights Wi in the ledger (Rayleigh, ESM, mass audit). Nodal masses in the eigen problem stay at their nodes for every convention, so OpenSees eigen periods do not depend on it.

## Config key

`OpenSees_Complete_Model_Config_V118.json` → `storey_mass_allocation_convention`. Absent = default; the key is never written as a default, so existing exports stay byte-identical.

| Value | Free nodes at the base elevation | Nodes between levels |
|---|---|---|
| `NBC_MID_HEIGHT_BASE_TO_FLOOR1` (default) | to floor 1 | §5.2 mid-height rule (`storey_index_for_elevation`) |
| `ETABS_BASE_ROW` | excluded (base row, outside W) | §5.2 mid-height rule |
| `ETABS_BASE_ROW_LINEAR_SPLIT` | excluded | split linearly between the level below and the level above; below storey 1 the level below is the base (excluded) |

`storey_shares(z, floors, base_z, convention)` returns `[(floor_index, fraction)]`; index `BASE` (-1) is the excluded base row.

## Relation to NBC 105:2025 §5.2 (printed p. 30)

§5.2 defines Wi as the load between the mid-heights of the adjacent storeys. The default follows it between floors and keeps the lower half of storey 1 in floor 1 so the total is preserved (the base carries no lateral level). In this building the only masses below the storey-1 mid-height (1.9 m) sit at z = 0, so `ETABS_BASE_ROW` gives the same Wi as a strict §5.2 reading in which the base owns the lower half of storey 1. `ETABS_BASE_ROW_LINEAR_SPLIT` is not the §5.2 rule: it reproduces the ETABS `Mass Summary by Story` values (Lump Mass = Yes), inferred from the exact ±215.463 kN roof/base fit in the [run finding §7.2](../../../validation/run_findings/GRAVITY_SUPPORT_REACTIONS_AND_RAYLEIGH_20261121.md). It preserves the first moment of mass about the base exactly.

## Single mass ledger

The assembler still checks floors + base row = active nodal seismic weight (`story_ledger_mass_error_percent` ≤ 1e-7 %). For a non-default convention the export report records `storey_mass_allocation_convention` and `story_ledger_base_row_excluded_weight_kN`, and the model data JSON records the convention so `audit_rayleigh_mass_elevations` applies the same rule. g = 9.81 m/s² (`components/nbc105/constants.py`).

Tests: `tests/test_storey_mass_convention.py`.

## 2026-12-01 — bounded exact-elevation reuse

The lookup factories capture a tuple of floor elevations and use a 256-entry LRU cache local to one operation. Keys are exact scalar elevations, not rounded bins. Cache misses call the original canonical functions unchanged; shares are immutable tuples. Separate model/case invocations receive fresh lookups. The default assembly branch still subtracts the unfactored vector directly; alternative convention branches retain fractional multiplication and sequence. No solver mass, restraint, load factor, tolerance or accumulation order changes.

Consumers: `assembly.prepare_complete_export`, `rayleigh_mass_audit.audit_rayleigh_mass_elevations`, and the story plan and original-object reconstruction in `story_mass_operator`. Implementation fingerprints intentionally change where scoped. Historical solver states must not be silently relabelled or reused.

### Controlled operation-level benchmark

Linux Python 3.13.5, seven alternating before/after wall-clock samples (median), synthetic 25 floors at 3.8 m spacing, 101 distinct exact elevations, 11,097 seeded random choices repeated across four patterns, 44,388 classifications per rule. Seed 7821. Each trial creates a fresh lookup. The benchmark used copied canonical function bodies and compared ordered result arrays; it additionally checked 221 floor/midpoint boundary probes. No ETABS/OpenSees execution or I/O; peak memory not measured.

| Rule | Original ms | Reuse ms |
| --- | ---: | ---: |
| Direct NBC floor index | 109.096 | 3.169 |
| NBC default shares | 141.153 | 3.028 |
| ETABS base row | 151.964 | 3.022 |
| ETABS linear split | 69.782 | 2.940 |

Every compared classification and boundary result matched exactly. These are operation timings, not total workflow speedups. Reproduce with `levels=[3.8*i for i in range(1,26)]`, `zvals=[0.0]+[h+d for h in [0.0]+levels[:-1] for d in (0.95,1.9,2.85,3.8)]`, `zs=random.Random(7821).choices(zvals,k=11097)*4`; compare lists of direct indices or tuple-converted shares to lists from fresh lookup factories, alternate order seven times and report median `time.perf_counter` elapsed. Deterministic regressions in `tests/test_storey_mass_convention.py` cover boundaries, finite-input rejection, bounded capacity, immutable shares and independent geometry snapshots.

Native ETABS/OpenSees floor matrix and complete export performance remain unverified.


### 2026-12-01 — fresh canonical-body benchmark replay

The earlier timings above are retained as historical benchmark evidence. The earlier temporary script is no longer available to independently inspect, so those values must not be presented as independently reproduced. A fresh local replay manually transcribed the executable bodies of `storey_index_for_elevation` and the validation/share/lookup functions from pinned Git blobs `3ed568965edb5c7af7ce349a826d272d0d76934e` and `240eb775621d1236502dea746ab3caa57ae6f0f4` (docstrings omitted; no formula rewrite). It used the same 44,388 seeded exact-elevation fixture described above, fresh caches and seven alternating repeats. Each timed output was compared to the original ordered array. In addition, 248 boundary probes ([-1.,0.,100.] plus each floor and adjacent-floor midpoint with offsets -2e-7,-1e-7,0.,1e-7,2e-7) matched exactly for all four rules.

| Rule | Original ms | Reuse ms | Speedup |
| --- | ---: | ---: | ---: |
| direct | 114.976 | 3.157 | 36.42x |
| NBC_MID_HEIGHT_BASE_TO_FLOOR1 | 149.618 | 4.112 | 36.39x |
| ETABS_BASE_ROW | 147.033 | 3.942 | 37.30x |
| ETABS_BASE_ROW_LINEAR_SPLIT | 67.646 | 4.604 | 14.69x |

Raw samples and compact JSON array fingerprints are appended to the original agent-edit record. Prefer these fresh measurements when reporting this operation. This is a copied-function benchmark on Linux CPython 3.13.5, not an import/run of the full repository module or a native building benchmark; peak memory not measured. The implementation and its existing regressions are unchanged.
