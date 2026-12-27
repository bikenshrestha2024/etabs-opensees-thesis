# When every member type is loaded most

[Source](../../../../components/nonlinear_time_history/member_windows.py) · [Report and choice of the intervals](member_windows_report.py.md) · [Intervals in use](peak_window.py.md) · [Modes and member forces](../nbc105/linear_foundation_combinations.py.md) · [Tests](../../tests/test_member_windows.py.md)

A full nonlinear record takes hours. This study finds the seconds that matter first. It follows every beam, column, wall, coupling beam, steel brace and damper through all matched pairs in both orders (component A in X with B in Y, and the reverse) and saves when each one is loaded most.

```powershell
python -m components.nonlinear_time_history.member_windows modes "<folder with M0 to M6>" "<work folder>" --name Tower4000
python -m components.nonlinear_time_history.member_windows find "<work folder>" --records "<layout folder with linked pairs>"
python -m components.nonlinear_time_history.member_windows_report "<work folder>/runs" "<new report folder>" --records "<same folder>"
```

`modes` takes about 1 min for each layout and `find` 4 to 6 min for each layout and stiffness case. `--workers` sets how many run together. Finished files are kept, so a stopped study goes on where it ended. Nothing is written in the layout folders.

| Part | How |
|---|---|
| Building | 48 modes of the assembled OpenSees model with P-Delta, and the forces of every member in each mode |
| Loading | Both components together, 2.5% damping, every sample of the record |
| Dampers | The force law of `common_sections.DAMPER` in line with its brace. The damper force acts back on all modes |
| Loss of stiffness | The first six modes soften with storey drift. They bend at 0.1% and keep half of the stiffness after that. Unloading keeps 15% of the loop. The values are fitted to nonlinear runs of this project and are no published values |
| Stiffness cases | `CASES`: expected, stiffer and softer. The interval must hold for all three |
| Demand | Force over the largest one of its kind, or the usual axial force with moment. For FVDs force and stroke |
| Intervals | Every quiet start with every length in `LENGTHS_S`, each from rest, with the part of the full record that it shows |

The [report](member_windows_report.py.md) compares the method with 17 finished nonlinear runs.

The study says when to look. It gives no force for a design and is no check of NBC 105:2025 main code §9.3, printed pp. 45–48. Members do not yield or break one by one here. Repeat it when new sizes change the periods by more than the stiffer or softer case.

Sources: Chopra and Goel (2002), [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), response as a sum of modes after yielding. Lin and Chopra (2002), [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179), and (2003), [doi:10.1061/(ASCE)0733-9399(2003)129:6(597)](https://doi.org/10.1061/(ASCE)0733-9399(2003)129:6(597)), nonlinear dampers with a flexible brace.
