# Modal, MRSM and LTHA without a form

The guided-header research layouts set `share_modal_basis` in their saved MRSM input. Use `--independent-axes` to repeat with a new model for each axis. Other configurations retain independent solves. Compare the modal shape, member, wall, reaction and storey CSVs for all six cases before extending reuse to another model type.

[Source](../../../../components/model/headless_stage_runs.py) · [Run all checks](run_all_checks.py.md)

Runs one stage with the same solver code, inputs, run folder, log and status that the main GUI writes. Saved runs appear in the usual result lists.

| Stage | Needs | Checks |
|---|---|---|
| `MODAL` | nothing | At least 90 % mass in X and Y, NBC 105:2025 §7.3 |
| `MRSM` | the static result of the same model and state, for the adopted periods of §5.1.3 and the site values | Six cases: X and Y, centred and ±5 % |
| `LTHA` | the static and modal results of the same model and state | One linked pair in one direction, damping at most 5 % |

Rayleigh damping is set at mode 1 and at the mode where both directions reach 90 % mass. LTHA stops when that mode was not found.

```powershell
python -m components.model.headless_stage_runs MODAL "<export>" --state ULS
```

LTHA uses the elastic model. A damped layout has no dampers there, and LTHA stops when its damper sizing review is missing, because the replaced steel braces would stay in the model. One pair is a check and not a record set for design.

## Recorder audit and stiffness review

The compatibility torsion trial shares the gravity state and modal basis between direct X and Y solves within one limit state, like the guided trial. Independent axes remain available for verification.
