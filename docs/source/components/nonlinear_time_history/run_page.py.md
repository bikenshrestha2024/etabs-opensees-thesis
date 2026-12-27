# Published page of one finished nonlinear run

[Source](../../../../components/nonlinear_time_history/run_page.py) · [Member checks](record_demands.py.md) · [Figures](result_book.py.md) · [Test](../../../../tests/test_run_page.py) · [Finished runs](../../../validation/20261227_DEPTH650_4000/QuickResults/Runs/README.md)

It turns the saved files of one run into a page for GitHub. It starts no analysis and sets no limit of its own.

| Function | What it does |
| --- | --- |
| `write` | Makes the folder of one run |
| `write_list` | Makes the list of all pages and `Runs.csv` from the `Values.json` of each page |
| `largest` | The member with the highest use of every check |

| File of a page | Content |
| --- | --- |
| `README.md` | Verdict, top movement, drift, base shear, every check with demand, limit, use, place and code clause, dampers, figures, link to the complete recorder output with its SHA-256 |
| `Checks.csv` | The same checks with full numbers |
| `Use_By_Storey.csv` | Highest use of every check in every storey, for sizing |
| `Dampers.csv` | Force, displacement, velocity and energy of every damper, in layouts with dampers |
| `01_Use.png` to `05_Damper_Peaks.png` | Use of every check, drift, top movement, storey shear by member group, dampers |
| `Values.json` | Main numbers for the list |

**What decides.** Only checks marked as deciding give the verdict. Side values inform, and the table says which check decides instead.

**What the page is not.** A run of chosen seconds is a sizing trial. NBC 105:2025 main code §9.3, printed pp. 45–48, asks for full records.

The program that follows the queue calls `write` a few minutes after a run ends and pushes the page as one commit. The page holds no local path.
