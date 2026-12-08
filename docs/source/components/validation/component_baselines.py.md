# Managed research component baselines

The batch runner calls the canonical parameter-study module once per packaged card and saves each worker's stdout and stderr. It verifies that a successful worker published a matching numerical report and a response CSV. Each component keeps its own output folder, with existing report, workbook, CSV and figure filenames. [Batch implementation](../../../../components/validation/component_baselines.py) · [Worker guide](parameter_studies.py.md)

Managed output is under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/RESEARCH_COMPONENT_BASELINES/<run-id>/`.

| Path | Contents |
| --- | --- |
| `00_INPUT_SOURCE/CASE_MANIFEST.json` | Fresh run identity, canonical worker SHA-256 and solver status |
| `00_INPUT_SOURCE/cards/` | Exact card bytes passed to the workers |
| `01_LOGS/` | Eight component logs and the batch log when launched from Module 14 |
| `02_RESULTS/Run_Summary.json` | Relative case names, copied card digests, worker exit codes and result status |
| `02_RESULTS/<model>/` | Per-component reports, numerical responses and associated files |

The runner publishes the batch summary atomically after all component attempts. A missing input or failed launch can leave the corresponding exit code null. A zero process exit with missing result files is recorded as failed. Successful batches carry `COMPLETED_SOLVER_ONLY`. Failed batches preserve the completed components. Engineering acceptance remains `NOT_VERIFIED`. [Module 14 guide](../../../programs/08_COMPONENT_RESULTS.md)
