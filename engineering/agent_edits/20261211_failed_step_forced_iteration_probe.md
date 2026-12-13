# Failed-step forced-iteration probe

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11.
- Diagnostic only; no solver or model file changed. Appended a section to `docs/validation/20261211_BASELINE_FAILED_STEP_LOCALISATION.md`.
- Result: no culprit element identified; displacement change is global sway at plan-centre nodes, unbalance change is a mass-times-acceleration readout. Element-level force ranking is the next check, NOT_RUN.
- Earlier failed-step comparison (all zeros) was a method fault: OpenSees reverts state after a failed step.
