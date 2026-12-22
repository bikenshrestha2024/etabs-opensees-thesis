# Solver-independent shared utilities and runtime conventions

**Active owner:** `components/shared/` · **Current Python modules:** 17 · **Status:** module navigation only; engineering acceptance requires independent evidence.

## Responsibilities and interfaces

**Inputs and authority:** Explicit model/load/solver inputs from module callers.

**Cross-module contracts:** Reusable eigen, transient, timing, response and status helpers.

**Output ownership:** No standalone results root; callers own their stages and evidence.

All modules follow [the active integration and latest-source policy](../../docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md) and [the uniform output structure](../../docs/architecture/UNIFORM_OUTPUT_STRUCTURE_20261122.md). Source EDB and workbook identity require actual SHA-256 verification; source file names, modification times and passing syntax tests never establish structural equivalence. Historical V134 module indexes are compatibility history, not an authoritative current file inventory.

## Current Python source files

- [case_status.py](case_status.py)
- [component_history.py](component_history.py)
- [component_transfer.py](component_transfer.py)
- [eigen_solver.py](eigen_solver.py)
- [execution_mode_boundary.py](execution_mode_boundary.py)
- [file_hashing.py](file_hashing.py)
- [gravity_transient_handoff.py](gravity_transient_handoff.py)
- [legacy_solver_stack.py](legacy_solver_stack.py)
- [member_actions.py](member_actions.py)
- [peak_tracker.py](peak_tracker.py)
- [response_recorders.py](response_recorders.py)
- [shell_actions.py](shell_actions.py)
- [repository_paths.py](repository_paths.py)
- [runtime_utilities.py](runtime_utilities.py)
- [timing.py](timing.py)
- [transient_runtime.py](transient_runtime.py)
- [workflow_registry.py](workflow_registry.py)

> This list reflects the current checked-in Python files. Do not delete, rename or relocate an active module until its importers, GUI callbacks, saved-case readers and native regression evidence have been verified together. Source-specific guides are under `docs/source/components/shared/` where available.
