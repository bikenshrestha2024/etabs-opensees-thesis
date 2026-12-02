# Benchmark exact data paths

Use Python 3.12 from the repository root. Choose a trusted Git revision because the command runs the earlier implementations of the three operations from that revision.

```powershell
python -m tools.benchmark_exact_data_paths --base 6aa882a08c9fab8a9a48729a10e53c87044e7fec
python -m tools.benchmark_exact_data_paths --base 6aa882a08c9fab8a9a48729a10e53c87044e7fec --profile
```

The command prints timings, traced allocation peaks and SHA-256 digests of the synthetic fixtures, results and measured working-tree files. It warms each function, alternates the execution order for seven repetitions and verifies byte-for-byte serialized equality after every timed and traced call. Profiling prints baseline call counts and timings separately. The hash fixtures use temporary binary files that the command removes after the run.

- Playback reconstructs 11,097 node displacements from 25 floors and one saved sample. Its output preserves node order and six components in m and rad.
- Beam validation audits 45,000 unique rows, then 50,001 rows with within-shard duplicates, cross-shard overlap and nonfinite values. It compares the complete ordered report.
- Provenance compares whole-file reads, the previous streaming helper and the current helper for 4 KiB and 32 MiB of fixed bytes.

Times cover each operation with prebuilt inputs and warm filesystem caches. Allocation peaks come from `tracemalloc` and exclude the prebuilt inputs. Native ETABS, OpenSees solver and Tk rendering timings require their own fixtures and run records. [Benchmark source](../../../tools/benchmark_exact_data_paths.py) · [Measured performance pass](../../review/ledger/20261202_EXACT_DATA_PATH_PERFORMANCE.md)

## Saved history and grouped viewer

Use `--histories` with Python's Tk support installed. The command creates a synthetic saved case with 12,000 rows and 72 channels, then compares the original and current inspections of the same CSV. It also runs both revisions' table and draw callbacks against 30,000 synthetic rows and 25 groups in headless Tcl. The result comparison covers plot arrays and order, table cells, and pagination caption. Rendering and input data construction are outside the timing.

```powershell
python -m tools.benchmark_exact_data_paths --base 4b243518e6f95de3ced58786d57021c06d12ebf0 --histories
```

[History audit and viewer measurements](../../review/ledger/20261202_HISTORY_AUDIT_AND_VIEWER_PERFORMANCE.md)
