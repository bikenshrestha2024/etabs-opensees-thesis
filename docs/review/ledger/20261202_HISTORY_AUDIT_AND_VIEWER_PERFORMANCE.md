# Streamed history audit and grouped viewer, 2026-12-02

This pass compares the working-tree implementations with Git baseline `4b243518e6f95de3ced58786d57021c06d12ebf0`. The measured operations are the saved Soil C case audit and the history viewer's plot and table preparation. The benchmark used Windows, Python 3.12.14, NumPy 2.5.3 and headless Tcl. Each operation ran seven warm alternating repetitions with byte-identical serialized results. [Raw timings, fingerprints and allocation peaks](../../../engineering/agent_edits/2026-12-02/history-audit-and-viewer-performance.json) · [Reproduction command](../../source/tools/benchmark_exact_data_paths.py.md)

| Operation | Baseline median | Updated median | Baseline → updated Python allocation peak |
| --- | ---: | ---: | ---: |
| Audit a history CSV, 12,000 samples and 72 response channels | 264.890 ms | 235.242 ms | 66,875,439 → 69,140 B |
| Prepare a filtered history plot and table, 30,000 rows and 25 groups | 111.919 ms | 29.223 ms | 2,421,855 → 3,206,975 B |

## Saved history audit

The strict CSV reader now feeds the existing accepted-state gate as an iterator. The gate keeps the first and latest times, sample count, and minimum and maximum adjacent increments as it validates every row. Plain dictionaries compare their key views directly with the expected channel set. The numeric validator keeps the built-in float path and lets plain strings go directly to the same float conversion. It still checks each channel, rejects missing and nonfinite values, and preserves original row objects. Clock checks retain their tolerance and precedence. On an invalid response the audit drains the remaining CSV so a later malformed record retains its original diagnostic. [Completion gate](../../source/components/nonlinear_time_history/full_record_gate.py.md) · [Soil C audit](../../source/tools/audit_soil_c_case_completion.py.md)

Regression tests cover streamed interval extrema, a generator that reuses a row object, error precedence and malformed CSV. A separate Windows replay compared both versions on the two public V138 startup histories, with 11 rows per orientation. The reports matched byte for byte when screened as truncated diagnostics. [V138 archived examples](../../../Worked_Example_V138)

## Grouped history viewer

The viewer reads the selected group and search text once per draw, shares the filtered rows with the table, and indexes plot rows by group in one pass. Sorted labels, filtered row order, numeric fallback time indices and the existing envelope rules are preserved. The group index accounts for the higher Python allocation peak. The benchmark exercises production callbacks and Tcl variables with stand-ins for Matplotlib rendering and Tk table insertion. [Viewer source guide](../../source/components/ui/history_inspection.py.md)

## Comments and citations

All 31 remaining UI symbols in the legacy citation queue now have an imperative summary and a References section pointing to the owning software source guide. The repository-wide queue moved from 290 to 259. This is software provenance alongside the existing scientific register. [Reference tag convention](../../REF_TAG_CONVENTION.md)

## Exact-source attestation

The integrated audit rejected two attestations that named the previous gate blob. Local reproduction confirmed `STALE_SOURCE_SHA` for `verify_accepted_history` and `compare_time_step_results`. The latter's comparison body is unchanged. Both contracts were reread and exercised by the full-record regression suite on source blob `af82d942ed38ceca0bd99aee76458e017a91b3e5`. The current ledger records only source inspection and tests, and the superseded rows are retained verbatim. [Integrated audit job](https://github.com/bikenshrestha2024/etabs-opensees-thesis/actions/runs/46921787849/job/143605018449) · [Superseded rows](20261202_HISTORY_GATE_SUPERSEDED_ATTESTATIONS.csv)

The timing fixtures are synthetic. The 32 physical supports, 44 wall mesh points, full 1.0D + 1.0L gravity case and separate NBC Table 5-1 seismic weight retain their project basis. EDB and workbook identities are unavailable for this pass. Same-source native solver timings, full project XY/YX responses and the remaining citation review are open. [Engineering acceptance gates](../../00_THESIS_ACCEPTANCE_GATES.md)
