# OpenSees Studio workbench controller

The controller opens a standalone Tk window or a child of the thesis workbench. It selects a saved ETABS export, reads its assembly and configuration fingerprints, and shows the converted node, frame segment and shell panel counts. The launcher's optional `--model-sha256` lets a returning Studio viewport reopen the same saved model. The controller verifies the selected case again before dispatching a view, analysis, or evidence action. [Controller](../../../../components/ui/opensees_studio_module.py) · [Case loader](opensees_studio_case.py.md)

**View converted model in Studio** opens the installed `.ospj` material review project, the source-based read-only viewport, or the legacy portable geometry project. The installed project opens with the literature material assignments and source-bound FVD devices. Its companions supply full material commands, RC fiber templates, and the audit. The portable project path is copied for **Ctrl+O** in Studio. **Select Studio executable…** remembers a Windows installation. **Start Studio** and **Open Studio project…** open independent native Studio sessions. **Assembly report** and **Load conversion audit** open the saved local evidence. Source file hashing, project generation and saved-run discovery use worker threads, while Tk owns window updates. [Installed project writer](opensees_studio_project.py.md)

The six analysis shortcuts open the existing Gravity, Modal, ESM, MRSM and linear/nonlinear time-history controls. Generated builder binding uses the case's export manifest, and ESM receives the exact case folder as an explicit constructor argument. The analysis tools retain their own input and execution gates. View-only exports disable analysis controls. [Program guide](../../../programs/OPENSEES_STUDIO.md) · [Analysis navigation](../../../programs/00_PROGRAM_INDEX.md)

**Numbered operations** opens the current numbered workflow beside the model,
with direct routing to case-aware controllers and an options dialog for
canonical commands. A selected export can be used for input readiness before
the assembly exists. Case-based operations check assembly identity, and
command dialogs refuse a changed selection before dispatch. The attached
Studio viewport opens this tab with `--operations`. [Operation routes](studio_workflow.py.md)

**Browse stage folder** opens the named stage directory in the owning export. A stage folder can contain results for several model versions. **Find saved runs for this model…** searches manifested runs in the owning export and requires the assembled-model SHA-256. It displays the solver status recorded by the analysis tool. The match identifies the assembly bytes. Interpret the run's limit state, support and mass policies, records and engineering acceptance from its own evidence. The controller preserves result file locations.

Focused tests cover owner dispatch without execution, failure cleanup, exact model matching on a shared rebuild owner, changed selections, and the standalone event loop. [Test guide](../../tests/test_opensees_studio_module.py.md) · [Engineering acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)
