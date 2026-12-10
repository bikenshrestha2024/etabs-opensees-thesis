# expanded_workbench_tabs.py — eight-model integrated visual material workbench

**Source:** [components/validation/expanded_workbench_tabs.py](../../../../components/validation/expanded_workbench_tabs.py)

**Scope:** Adds Concrete02, ConcreteCM, SteelMPF and E-SFI/SFI numerical wall-source panels inside the established Tk workbench. The existing Concrete01/Steel02/FVD/BRB/wall response plots remain, and the full library tab opens 8-model editing/results, device recorder checks and measured FVD fitting.

**Inputs:** source cards from Material_Catalog, explicit measured CSV when supplied, active native OpenSeesPy environment (only when executing), and saved run folders. Default material inputs are illustrative. Any selected card is copied into an isolated new timestamped run directory.

**Outputs:** the tab stores `input.json` in `00_INPUT_SOURCE`, `run.log` in `01_LOGS`, response histories and reports in `02_RESULTS`, `Parameter_Study.xlsx` in `03_EXCEL`, `response.png` in `04_FIGURES`, and the optional native command trace in `06_REVIEW`. The `parameter_studies` worker retains its flat CLI interface for existing callers. The tab confirms worker exit and a matching report and checks required files before marking the manifest `COMPLETED_SOLVER_ONLY`. A failed wall run retains the worker diagnostic and any partial history in `02_RESULTS`. The tab labels partial histories and enables playback only for completed results.

**Research:** PEER Report 2015/12 Appendix B.3, Kolozvari et al. (2023), DOI 10.1016/j.engstruct.2023.116700, and OpenSees official material/element documentation. These references support benchmark formulations only. The actual nonlinear 25-storey building, material calibration and independent experiments are not verified by UI plotting.

**Tests:** tests/verify_expanded_workbench_tabs.py (source/card validation and CSV checks, solver-free); manually run 10_MATERIAL_DEVICE_VALIDATION.py in Windows Python 3.12 and perform native component runs for each tab.

The measured FVD button asks for a parent folder. It passes a new timestamped child to the Module 09 CLI for exclusive reservation and writes the process log beside that child. This avoids creating a log inside an output directory that the CLI requires to start empty. The regression invokes the actual button callback with a controlled process boundary and the real directory reservation. Existing result folders and the measured input stay intact. Fit and qualification requirements are described in the [calibration guide](../../../programs/30_FVD_EXPERIMENTAL_CALIBRATION.md).

[Source index](../../00_SOURCE_GUIDE_INDEX.md) · [Engineering gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

## 2026-12-01 — docstring and citation pass

Added docstrings to 22 previously undocumented definitions and verified [REF] tags to 5 public symbols (`add_material_tab`, `catalog_for`, `install_extra_tabs`, `source_card`, `validate_measured_csv`).
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: GUI documentation only; numerical material studies are not experimentally or project validated.
