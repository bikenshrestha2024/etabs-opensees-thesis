# building_exploratory_gui.py — Building NLTHA graphical control and research-run safety

**Python source:** [components/ui/building_exploratory_gui.py](../../../../components/ui/building_exploratory_gui.py)
**Current Git blob SHA:** 6bf4179a76cfc1597309807715693f74205a93e0
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Controls research building material selection, wall configuration, transient system, output folder, diagnostic toggles and presentation of logs/results through GUI execution.

## Explicit assumptions and known deficiencies
Provide visible grouping for assumed versus calibrated inputs and for short probe versus full record. UI can display analysis outcomes but cannot independently establish solver convergence or specimen calibration.

## Required thesis engineering changes
Add explicit preview of input model/record hashes, ULS/SLS, XY/YX and damping; provide cancel, safe run folder selection, progress updates, selected test evidence and links to file-specific validation reports. Avoid silent exceptions.

## Cited scientific context
R01, R02, R05, R10; documents for literature-based controls, not a GUI physics benchmark.
References are indexed in [the research source register](../../../00_RESEARCH_REFERENCES.md). Paper citations establish appropriate model context, not code validation.

## Required regression output
Unit/metadata tests, isolated material or wall benchmarks, complete solver log, model+record hashes, type-safe status, full-record duration and independent ETABS/experiment comparison. Avoid marking a case verified if any gate remains unresolved.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md) · [G00–G10 acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)



## 2026-11-15 one-storey probe process working directory

The 1-wall-quadrilateral diagnostic worker launches `python -m components.nonlinear_time_history.one_storey_wall_probe`. The historical root facade changes `__file__`, which previously made the derived subprocess `cwd` point outside the actual runtime. The new `_runtime_repo_root()` uses the facade's `_component_source` when present and the direct component path otherwise. This only corrects the module-search directory, not wall topology, loads, material values, condensation or nonlinear solver behavior. The isolated element probe is **not** full-building NLTHA.

## 2026-11-25 exploratory convergence settings
The convergence recovery panel exposes the research-only final 1e-6 tolerance as an unchecked option and maximum iterations per attempt (default 40). The shared engine validates both before launch. The saved configuration records the choice, and completed/truncated case messages report the number of relaxed steps. No relaxation is enabled by default. GUI rendering and native convergence remain unverified.

## 2026-11-25 default tolerance decision
The unchecked Strict tolerance (1e-7) option selects 1e-6 by default and 1e-7 when checked, with no final fallback in either new GUI mode. The saved config and completion count identify actual tolerance policy. This replaces the previous opt-in relaxation checkbox.

## 2026-12-06 — historical PR #373 platform-aware panel regression

The panel test no longer uses the X11 DISPLAY variable as a universal requirement. It attempts Tk construction, skips only when Tk is absent or on Linux when X11 DISPLAY is absent and Tk raises TclError, and re-raises unexpected display errors. This enables actual Windows test execution where Tk is present; it does not certify Windows behavior from Linux. Local Linux CPython 3.13.5/Tk 8.6 with DISPLAY removed reproduced the expected headless TclError. The configured display in the local container was unavailable; no actual panel rendering or native analysis occurred. Production regression: `tests/verify_exploratory_options.py`.

## 2026-12-08 — saved trial recovery

The recovery button asks for the original run and publishes under the selected assembled export. The worker returns its result through the existing GUI queue. The latest output folder opens the new diagnostics case, and the status names any configured orientation with a missing saved history. The building response viewer renders saved history in memory. **Save plot…** publishes a new PNG or PDF to an explicitly selected filename. [Module 27 guide](../../../programs/15_BUILDING_NONLINEAR_TRIAL.md#recover-a-saved-trial)

## Recorders and RC fibre mesh

The frame **Recorders and RC fibre mesh** sets `component_transfer` (checkbox, on) and `rc_fiber_mesh` (list, REFERENCE) of the
[runner configuration](../nonlinear_time_history/building_exploratory.py.md#component-recorder-and-rc-fibre-mesh).
