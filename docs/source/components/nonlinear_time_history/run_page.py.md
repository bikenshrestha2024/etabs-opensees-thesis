# Published page of one finished nonlinear run

[Source](../../../../components/nonlinear_time_history/run_page.py) · [Member checks](record_demands.py.md) · [Figures](result_book.py.md) · [Complete set of one earthquake](set_report.py.md) · [Test](../../../../tests/test_run_page.py) · [Finished runs](../../../validation/20261227_DEPTH650_4000/QuickResults/Runs/README.md)

It turns the saved files of one run into a page for GitHub. It starts no analysis and sets no limit of its own.

| Function | What it does |
| --- | --- |
| `write` | Makes the folder of one run |
| `write_list` | Makes the list of all pages and `Runs.csv` from the `Values.json` of each page. `building` is the name in its title |
| `largest` | The member with the highest use of every check |
| `peaks` | Largest force, moment, torsion, rotation and strain of every member type, with its storey and member |
| `small` | Saves a picture small enough for the page and keeps the colour of small marks |

| File of a page | Content |
| --- | --- |
| `README.md` | Verdict, top movement, drift, base shear, every check with demand, limit, use, place and code clause, dampers, figures, link to the complete recorder output with its SHA-256 |
| `Checks.csv` | The same checks with full numbers |
| `Use_By_Storey.csv` | Highest use of every check in every storey, for sizing |
| `Dampers.csv` | Force, displacement, velocity and energy of every damper, in layouts with dampers |
| `01_Use.png` to `05_Damper_Peaks.png` | Use of every check, drift, top movement, storey shear by member group, dampers |
| `Values.json` | Main numbers for the list, length of the whole earthquake, links with SHA-256 and the edition of the page |
| `Storeys.csv` | Drift, displacement, storey shear and floor acceleration of every storey |
| `Member_Peaks.csv` | Result of `peaks`: beams, columns, walls, piers, steel plates, coupling beams, braces, dampers |
| `Steel_plates.csv`, `Concrete_strengths.csv`, `Section_strengths.csv` | The tables of the same name in the [run report](report_tables.py.md) |
| `Earthquake.png` | Whole earthquake with the calculated seconds marked |
| `Base_Shear_Roof.png`, `Beam_Loop.png`, `Column_Loop.png`, `Brace.png` and others | Hysteresis and force against displacement, listed in `CURVES` |

The curves and the storey, member and strength files need a run that went through `run_report.build`. The Excel workbook and the Word report of the run are larger. They are files of the GitHub release, and the page links them.

`EDITION` counts the content of the page. The publishing program writes a page of an older edition again.

**What decides.** Only checks marked as deciding give the verdict. Side values inform, and the table says which check decides instead.

**Remark.** `plate_remark` adds one sentence when a run saved fewer than six steel plate forces. Such a run is repeated at the very end.

**What the page is not.** A run of chosen seconds is a sizing trial. NBC 105:2025 main code §9.3, printed pp. 45–48, asks for full records.

The program that follows the queue calls `write` a few minutes after a run ends and pushes the page as one commit. The page holds no local path.

## One highest value

The report of one run does not judge joints and columns bent in both directions, and it only compares the wall shear beside the plate. The results table of all runs judges them. `agree` gives every page the highest value of that table, so the page, the list of runs, the results and the form name the same one. The publisher calls it after every finished run, for the earlier pages too.
