# Standalone elastic cantilever benchmark

Run `python tools/run_standalone_benchmark.py --out OUTPUT_FOLDER` with
OpenSeesPy installed. The command runs the synthetic two-node benchmark in
[`src/opensees_engine/standalone.py`](../src/opensees_engine/standalone.py.md).

The selected folder holds `standalone_input.json` and `standalone_results.json`.
The result includes the input's model SHA256, the numerical responses, and the
independent axial comparison. The reported status covers only this cantilever.

The command stages both strict JSON files, then publishes the input followed by
the result. Solver or serialization errors leave the previous pair in place. A
completed solve with a failed axial comparison publishes `BENCHMARK_FAIL` and
exits with an error. A replacement failure follows the shared rollback rules.
Readers opening both files during a refresh can check their model identity
before using the result. [Report publication guide](audit_report_publication.py.md)

## Managed output

Run `python tools/run_standalone_benchmark.py --output-root EXPORT_ROOT` to save
a fresh run beneath `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/STANDALONE_ELASTIC_BENCHMARK/`
in an existing export folder. The command prints the run path. Use `--out`
to publish the flat pair or `--output-root` to create a managed run.

- `00_INPUT_SOURCE/standalone_input.json` holds the input, and the adjacent `CASE_MANIFEST.json` records its model fingerprint and run status.
- `02_RESULTS/standalone_results.json` holds the completed numerical results and independent axial check. The model fingerprint matches the input in this run.

The managed run saves its input before solving. A solve error keeps the input
and records `FAILED` in the manifest. An interrupted solve records `INTERRUPTED`.
An axial check that fails after a completed solve also saves `BENCHMARK_FAIL`
in the results. A successful check
records `COMPLETED_SOLVER_ONLY`, with engineering acceptance `NOT_VERIFIED`.
