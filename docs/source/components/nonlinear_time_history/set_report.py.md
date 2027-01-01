# One earthquake with all layouts side by side

[Source](../../../../components/nonlinear_time_history/set_report.py) · [Page of a run](run_page.py.md) · [Run report](run_report.py.md) · [Test](../../../../tests/test_set_report.py) · [Published sets](../../../validation/20261227_DEPTH650_4000/QuickResults/Sets/README.md)

A set is one earthquake in both directions, XY and YX, with the layouts M0 to M6. The module reads the published pages of the runs, so it needs no run folder and starts no analysis.

| Function | What it does |
| --- | --- |
| `load` | Collects the pages of one earthquake and compares them with the list of runs. It names the finished runs, the waiting runs and the complete directions. With `results`, the tables of `size_results.read`, it takes the same checks as the results and the form. They include joints, columns bent in both directions and the axial force, which are judged after the run. It also adds one column with the highest value of gravity, ESM and MRSM. A method without values gets no column |
| `tables` | Makes the tables below |
| `write_page` | Writes the page, its figures and its CSV files |
| `write_office` | Writes the Excel workbook and the Word report |

| Table | Content |
| --- | --- |
| Runs | Top displacement, drift, base shear and highest use of every run, with links to its files |
| All methods | Highest use of every member type and layout by gravity, ESM, MRSM and NLTHA, with formulas for the largest use and the result |
| Nonlinear checks | Every check with its use in each layout, the place of the largest, demand, limit and code clause |
| Linear checks | Every linear check with its use by method |
| Member peaks | Largest force, moment, torsion, rotation and strain of every member type in each layout |
| Drift, Movement, Storey shear | Every storey, layout and direction, with Excel charts |
| Concrete strengths, Section strengths | [Unconfined and confined strength](../nbc105/member_strengths.py.md). Equal rows of several layouts stand once |

**What the result means.** "Met" says that no use in the row is above 1.00. A missing run leaves its cell empty and is named as waiting. It never counts as met.

**Linear uses.** The caller gives them, because each study has its own check tables. For the current building the publishing program reads them from the member and frame checks of the study.

**Limits.** The runs calculate chosen seconds of an earthquake. NBC 105:2025 main code §9.3, printed pp. 45–48, asks for full records. The set is a research result and no design approval.
