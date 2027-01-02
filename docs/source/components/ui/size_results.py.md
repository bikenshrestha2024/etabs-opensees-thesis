# Results for the final sizes

The Excel and Word buttons compare the coverage printed in each available report.
They open the copy with more finished intervals. For the same count, the copy
with more matching reference pages wins. This matters when the queue creates its
summary just before publishing the newest page. Incomplete Office files are skipped.

The **Damper peaks** worksheet and Word table group M2, M4 and M6 by beam bar
schedule. Each ratio carries its own motion, direction, part, storey and axis.
The force and travel maxima can occur at different storeys. An unresolved
identity, duplicate interval or missing check leaves the group open.

A green run needs a finite, nonnegative ratio for every required check, once each, with matching layout, motion, orientation and part. M0 and M2 have no brace rows. Only M2, M4 and M6 require damper force and stroke. A confirmed excess takes priority over incomplete evidence. “Not checked” includes incomplete tables. A pass covers the governing checks for the saved interval only.

[Module](../../../../components/ui/size_results.py) · [Script that writes the tables](../../../validation/20261231_FINAL_RUNS/size_report.py) · [Results page](../../../validation/20261231_FINAL_RUNS/QuickResults/Sizes/README.md) · [Tests](../../../../tests/test_size_results.py)

Third tab of the run form. It answers one question: do the sizes hold in every run so far?

| View | Shows |
| --- | --- |
| Sizes and D/C ratios | Size of every member kind, highest use in gravity, ESM and MRSM, highest use in the nonlinear runs with its run and storey, and the decision |
| NLTHA: drift, displacement, base shear | Every finished run: top storey displacement, largest storey drift and largest base shear in X and Y, and the highest D/C ratio |
| NLTHA: D/C ratio by layout | All checks for M0 to M6, also the shear of the joints |
| Gravity, ESM and MRSM together | Period, base shear, drift and top displacement at ULS and SLS, and the use of every member |
| NLTHA only | Highest check of every member in the nonlinear runs, with its run, bars, storey and clause |
| Gravity only, ESM only, MRSM only | D/C ratio of every member in M0 to M6 for the load cases of that method alone, with place and load case. ESM and MRSM also have drift, top displacement and base shear |

A line above the table names the strength. Gravity, ESM and MRSM use the unconfined design strength: 20.1 MPa for the concrete and 478.5 MPa for the bars. NLTHA uses the confined concrete (39.6 to 63.4 MPa), 36 MPa in the cover and 550 MPa in the bars.

The values of the single methods are in `Methods.csv`. [linear_methods.py](../../../validation/20261231_FINAL_RUNS/linear_methods.py) writes it from the member checks of all seven layouts and stops when its highest value differs from `Linear.csv`. Hoops, joints and the horizontal wall bars have no load case of their own, because they are designed for the strength of the member. They stay in the view with all methods together.

Layout, earthquake, direction and bars can be chosen. **Latest** and **earlier** are the two bar sets of the runs. Gravity, ESM and MRSM have no earthquake and use the latest bars, so only the layout counts there. A D/C ratio is demand over limit, and 1.00 is the limit. Choose one earthquake to compare the layouts, because they have different finished runs.

## Where the values come from

- **Nonlinear runs:** strain of the confined concrete, real strength of the stirrups, and the limits listed in the [run page](../../../validation/20261231_FINAL_RUNS/README.md#which-strength-decides). Short intervals in one direction. NBC 105:2025 main code §9.3, pp. 45–48, asks for full records.
- **Gravity, ESM and MRSM:** design strengths of NBC 105:2025 Annex A, pp. 60–80. The displacements are design displacements with P-Delta. The beam values belong to the [continuous bars](../../../validation/20261231_BEAM_BARS/README.md), as in every run from 1 January 2027 on. The column *Bars* names the runs with the earlier ones.
- **Highest D/C ratio:** counts the shear left in the wall concrete beside the plate as well. The review window of a run shows that value as a comparison, so its highest ratio can be a little lower, for example 0.66 against 0.70 in M1 Chi-Chi YX.
- **Drift limits:** 2.5 % at ULS and 0.6 % at SLS, NBC 105:2025 main code §5.5.3, p. 37.

## One line per run

`by_run` gives PASS or FAIL, the highest D/C ratio and the governing member of every finished run. `members_of` gives the highest check of each member in one run, in plain words. `sentence` says in one line whether all runs pass. The [member review tab](damper_review.py.md#member-review) shows them.

Excel and Word have a table with the [clause and source of every check](../validation/check_sources.py.md).

## Update

The combined Excel workbook names the reinforcement edition on Response, Checks and References. The dashboard and the Word summary state how many run pages were matched. Word groups comparisons above unity by their highest ratio. Coverage excludes unavailable pages and the earlier critical set. Refer to Review 63 for that set. The sizes tab shows Review or No data when the selected records cannot support a Keep decision.

The publisher calls `size_report.update` after every finished run. The tab reloads the tables on change. `folder(outputs)` uses the queue's `Results` tables when they hold at least as many runs as the published tables. The publisher exports the local reports first, then renews the indexed copies in `REPORTS` after staging the new reference page.
