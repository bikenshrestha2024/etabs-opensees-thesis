# V141 slab benchmark replay

The runner executes the archived slab benchmark with the current Python interpreter. Install OpenSeesPy in that interpreter and select an existing project export or a dedicated local output directory with `--project`. The isolated slab model can run from a standalone directory. [Runner source](../../../tools/run_v141_slab_benchmark.py) · [Original benchmark](../../../Reproducibility_Checks_V141/benchmark_v141.py)

The runner hashes the archive script and copies those exact bytes into a temporary workspace. It prepares the historical `work` path and runs the script in a subprocess with Python assertions enabled. The workspace is discarded after the check. The benchmark still uses the original five mesh sizes, 6 m square panel, supports, material stiffnesses, beams and uniform 4 kN/m² pressure.

New results belong to `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/V141_SLAB_BENCHMARK/<run-id>/`.

| File | Contents |
| --- | --- |
| `00_INPUT_SOURCE/CASE_MANIFEST.json` | Executed script checksum, run status and engineering scope |
| `01_LOGS/Native_Run.log` | Python and OpenSeesPy versions, subprocess output and errors |
| `02_RESULTS/V141_Slab_Benchmark.json` | Original numerical report written by the current solver |

Before publication the runner checks the complete mesh roster, finite responses, reaction balance within `1e-5 kN` and the archived bending contrast between the first two meshes. A failed replay retains the log, marks the case `FAILED` and leaves the result folder empty. An interrupted replay marks the case `INTERRUPTED`. Success records `COMPLETED_SOLVER_ONLY` and prints the report path. Source-matched project reproduction and engineering acceptance require separate evidence. [Archived checks](../../../Reproducibility_Checks_V141/README.md)
