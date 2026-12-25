# Tests of the added recorders

[Test](../../../tests/test_recorder_additions.py) · [Recorders](../components/nonlinear_time_history/full_recorders.py.md) · [Member energy](../components/nonlinear_time_history/member_energy.py.md)

- The supports record three forces and three moments, and the base moment balances the load.
- The energy of the member kinds adds up to the total of the energy balance.
- Each member gets its kind and storey, and one row even when it is built from several elements.
- A buckling brace records its midspan force and the stress and strain of the tube, and of the ribs when it has them.
- `Brace_Envelopes.csv` holds the largest and smallest force and extension with their times.
- The result book reads runs with and without the new energy columns.

```powershell
python -m pytest -q tests/test_recorder_additions.py
```
