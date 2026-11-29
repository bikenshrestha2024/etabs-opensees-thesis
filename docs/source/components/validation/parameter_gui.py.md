# parameter_gui.py — source documentation

**Python source:** [components/validation/parameter_gui.py](../../../../components/validation/parameter_gui.py)
**Git baseline content SHA:** 8c5295d4909792d9f4f1f953d9209c55e096a99e
**Subsystem:** Code criteria, benchmark comparison and experimental evidence
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the validation implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R04 R05 R10 R12 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-29 — result image display recovery

The material setup display callback destroyed the prior graph before loading response.png. Real missing and malformed PNG files reproduced uncaught errors and loss of the prior graph. Decode/resize/create the image before replacing prior widgets, close the image file, and return an explicit boolean result. On image preparation failure, report RESULT DISPLAY FAILED, include the attempted and previous output paths, preserve the prior graph and latest displayed path. The catalog completion callback now consumes that result and distinguishes subprocess failure from viewer failure rather than claiming completion first. Actual isolated Python execution of exact retrieved callbacks with real PNG files, controlled Tk boundary and simulated viewer return: display 1/3 before, 3/3 after; catalog 1/2 before, 2/2 after; extracted callbacks compiled. Full production regression pending CI. No native structural run, report provenance acceptance or rendered Tk validation is implied. Widget construction/packing errors after image preparation, busy-state race and closed-window lifecycle are separate remaining issues.

## 2026-11-29 — material run completion ordering

The setup worker cleared the busy flag in its own finally block, before Tk processed the queued result or error callback. This allowed another same-tab run to start while an older completion was still pending. Route success and failure through one completion function on the UI thread, release busy in its finally block, and report viewer exceptions and worker-start exceptions with the output path. Other tabs retain independent state. The native subprocess command and material settings are unchanged. Actual local Python replay of the retrieved run callback, with real minimal Python child processes and real temporary input/log files plus controlled scheduler, validation and viewer boundaries: baseline three failed assertions and one thread-start exception; revised all four tests passed. Both callback versions compiled. Local replay emitted a ResourceWarning about the pre-existing unclosed subprocess stdout; subprocess ownership/closed-window shutdown and actual Tk scheduling are not verified or fixed by this patch. Full production regression pending CI. No structural solver run or physical acceptance implied.

## 2026-11-29 — material worker process ownership

The Stage 03/04 setup worker launched a subprocess before opening its log and did not explicitly close stdout. A rejected log-delivery callback could also abandon a live child. Open the log before starting the child, use the Popen context to close stdout and reap the process, and on a streaming/delivery exception terminate an active child with a five-second wait and kill fallback. This is not a numerical solver timeout or a new cancellation control. Preserve the native command and existing success/error completion callback. Actual isolated Python replay of the exact retrieved worker body with real temporary files and child interpreters and controlled UI delivery: four failing subcases before, four passing after (2.001 s), both versions compiled. The test manually cleaned up baseline children. No native solver run or rendered GUI was performed. Permanent failure of the completion scheduler, arbitrary process descendants and user-requested cancellation are not verified by this patch. Production regression pending CI.
