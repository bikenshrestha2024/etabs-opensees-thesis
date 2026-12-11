# OpenSees database restart feasibility

- Model: Claude Sonnet 5.5 (session label). Date 2026-12-11. Requested by the user: add a way to start from a previous run.
- Diagnostic wrapper only (not committed); no runner, model or solver file changed. Added `docs/validation/20261211_OPENSEES_DATABASE_RESTART_FEASIBILITY.md`.
- Result: `ops.save` works, `ops.restore` fails with "domain failed to recvSelf". Native restart is not usable for this model. Offending class not identified.
- Not built: any restart feature, because a restart without material history would not be a continuation.
