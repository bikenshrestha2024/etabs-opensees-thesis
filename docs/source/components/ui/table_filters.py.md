# Filters above a table

[Module](../../../../components/ui/table_filters.py) · [Tests](../../../../tests/test_table_filters.py) · [Form](trial_runs.py.md)

`Filters` draws one list for each name, for example Layout, Earthquake and Direction, and a **Show all** button. All tabs of the run form use it, so the filters look and work the same.

| Part | Does |
| --- | --- |
| `offer(rows)` | Fills the lists with the values that occur in the rows. A choice stays when its value is still there |
| `keep(rows)` | Gives the rows that fit all choices |
| `choose(...)`, `clear()` | Set or clear the choices and show the table again |

`kept` and `options` do the same without a window.
