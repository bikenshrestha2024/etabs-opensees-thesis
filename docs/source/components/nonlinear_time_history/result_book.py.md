# NLTHA result book

[Source](../../../../components/nonlinear_time_history/result_book.py) · [Recorders](full_recorders.py.md) · [Run form](../ui/studio_damped_nltha.py.md)

Draws the figures of a finished run from its saved files. Each new run creates its book when it ends. The run stays valid if only the figures fail.

```powershell
python -m components.nonlinear_time_history.result_book "<run folder>"
python -m components.nonlinear_time_history.result_book --compare "<new folder>" --layout M0="<run>" --layout M2="<run>"
```

`RESULT_BOOK` holds one PNG per figure, `Result_Book.pdf`, `Storey_Results.csv` and `Result_Book.json`. A later book gets a new number and never replaces an earlier one.

| Figure | Level |
|---|---|
| Storey drift with the NBC 105:2025 §5.5.3 limit, floor displacement, floor acceleration, drift at the last step | Both |
| Storey shear and overturning moment, total and by member group | Both |
| Roof displacement history, base shear against roof displacement | Both |
| Damper loops, peak force and displacement of every damper | Both, damped layouts |
| Energy balance, column axial force range | Both |
| Coupling-beam rotation and shear loop, pier shear ratio, beam and column plastic rotation | Nonlinear RC |

A figure without recorded data is listed under `missing_data_for`. It is never drawn from other data. Titles state when a run covers only part of the record. Damper velocity is the slope of the saved displacement. Drift at the last step is a residual drift only after the building has come to rest.

`compare` accepts runs with the same earthquake pair, direction, limit state, level, damping, material options and length. It refuses all others.

The energy terms follow Uang and Bertero (1990), see [energy balance](energy_balance.py.md). Colours come from a palette checked for colour-blind readers.
