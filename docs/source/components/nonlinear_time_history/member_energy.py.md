# Energy of each member

[Source](../../../../components/nonlinear_time_history/member_energy.py) · [Test](../../tests/test_recorder_additions.py.md) · [Energy balance](energy_balance.py.md) · [Result book](result_book.py.md)

The energy balance already adds the work of all elements at every step. This module keeps the same work apart for each kind of member and for each member. It asks the solver for nothing extra, so it changes neither the results nor the balance.

| File in the run folder | Content |
|---|---|
| `Energy_By_Member_Kind.csv` | work in kJ of beams, columns, walls, coupling beams, slabs, braces, dampers and links at every saved step |
| `Member_Energy.csv` | member, kind, storey and work in kJ at the end of the run |

A buckling brace and a coupling beam are built from several elements. They get one row with the sum. `element` is the first element of the brace or the hinge of the beam.

The work holds the recoverable strain energy too. After the shaking it is close to the energy lost in cracks, yielding and friction. The Excel report lists the kinds in its energy table, and the result book draws them.
