# Results for the final sizes

The Excel and Word buttons compare the coverage printed in each available report.
They open the copy with more finished intervals. For the same count, the copy
with more matching reference pages wins. This matters when the queue creates its
summary just before publishing the newest page. Incomplete Office files are skipped.

The **Damper peaks** worksheet and Word table group M2, M4 and M6 by beam bar
schedule. Each ratio carries its own motion, direction, part, storey and axis.
The force and travel maxima can occur at different storeys. An unresolved
identity, duplicate interval or missing check leaves the group open.

A green run needs one identified reinforcement schedule and one finite, nonnegative ratio for every required check, with matching member family, layout, motion, orientation and part. M0 and M2 have no brace rows. Only M2, M4 and M6 require damper force and stroke. A confirmed excess takes priority over incomplete evidence. A pass covers the governing checks for the saved interval only.

The **NLTHA only** table and individual member reviews report each family separately. The coverage column counts complete intervals over applicable intervals. A missing, duplicate, mislabeled or invalid check leaves the family **Not checked**. A peak can still appear beside that status. **Absent** means the selected layouts contain no such hardware. An interval with no damper cannot fill in a missing stroke measurement on M2. Filtering by schedule cannot resolve conflicting identities for the same interval.

[Module](../../../../components/ui/size_results.py) · [Script that writes the tables](../../../validation/20261231_FINAL_RUNS/size_report.py) · [Results page](../../../validation/20261231_FINAL_RUNS/QuickResults/Sizes/README.md) · [Tests](../../../../tests/test_size_results.py)

Third tab of the run form. It answers one question: do the sizes hold in every run so far?

| View | Shows |
| --- | --- |
| Sizes and D/C ratios | Size of every member kind, highest use in gravity, ESM and MRSM, highest use in the nonlinear runs with its run and storey, and the decision |
| NLTHA: drift, displacement, base shear | Every finished run: top storey displacement, largest storey drift and largest base shear in X and Y, and the highest D/C ratio |
| NLTHA: D/C ratio by layout | All checks for M0 to M6, also the shear of the joints |
| Gravity, ESM and MRSM together | Period, base shear, drift and top displacement at ULS and SLS, and the use of every member |
| NLTHA only | Highest check of every member in the nonlinear runs, with its run, bars, storey and clause |
| Three comparison views | Change by outrigger, belt, cap and dampers, M1 to M6 against M0, and the balance of the goals ([guide](layout_comparison.py.md)) |
| Gravity only, ESM only, MRSM only | D/C ratio of every member in M0 to M6 for the load cases of that method alone, with place and load case. ESM and MRSM also have drift, top displacement and base shear |

A line above the table names the strength. Gravity, ESM and MRSM use unconfined design strengths of 20.1 MPa for the concrete and 478.5 MPa for the bars. In NLTHA, the frame cores and wall ends use confined concrete. The cover and wall webs remain unconfined. The range varies by reinforcement schedule. See the selected interval's **Concrete** rows in the [run queue](run_queue.py.md) for the recorded values.

The values of the single methods are in `Methods.csv`. [linear_methods.py](../../../validation/20261231_FINAL_RUNS/linear_methods.py) writes it from the member checks of all seven layouts and stops when its highest value differs from `Linear.csv`. Hoops, joints and the horizontal wall bars have no load case of their own, because they are designed for the strength of the member. They stay in the view with all methods together.

Layout, earthquake, direction and bars can be chosen. **Latest** and **earlier** are the two bar sets of the runs. Gravity, ESM and MRSM have no earthquake and use the paired bars of new runs, so only the layout counts there. A D/C ratio is demand over limit, and 1.00 is the limit. Choose one earthquake to compare the layouts, because they have different finished runs.

## Where the values come from

- **Nonlinear runs:** strain of the confined concrete, real strength of the stirrups, and the limits listed in the [run page](../../../validation/20261231_FINAL_RUNS/README.md#which-strength-decides). Short intervals in one direction. NBC 105:2025 main code §9.3, pp. 45–48, asks for full records.
- **Gravity, ESM and MRSM:** design strengths of NBC 105:2025 Annex A, pp. 60–80. The displacements are design displacements with P-Delta. The beam values belong to the [continuous bars](../../../validation/20261231_BEAM_BARS/README.md), as in every run from 1 January 2027 on. The column *Bars* names the runs with the earlier ones.
- **Highest D/C ratio** includes residual wall shear in the concrete and jamb links after subtracting the simultaneous plate shear. The individual run report lists this as a comparison. The final project table includes it among governing checks, so the two maxima can differ.
- **Drift limits:** 2.5 % at ULS and 0.6 % at SLS, NBC 105:2025 main code §5.5.3, p. 37.

## One line per run

`by_run` gives PASS, FAIL or Not checked, the highest D/C ratio and the governing member of every finished run. `members_of` gives the highest check of each family in one run, in plain words. `sentence` reports how many runs pass, fail or remain unchecked. The [member review tab](damper_review.py.md#member-review) shows them.

Excel and Word have a table with the [clause and source of every check](../validation/check_sources.py.md).

## Update

When opening Excel or Word, Studio compares the number of finished runs, then matched reference pages, then matched cover audits. This keeps a publisher copy with identical run and page counts from hiding the later audit. If all three counts tie, the local queue copy opens.

The combined Excel workbook names the reinforcement edition on Response, Checks and References. The dashboard and the Word summary state how many run pages were matched. The **Review by bars** worksheet groups comparisons by installed reinforcement and identifies the peak run, storey and element. Word lists groups above unity for each schedule. Coverage excludes unavailable pages and the earlier critical set. Refer to Review 63 for that set. The sizes tab and both reports use the same coverage checks before recommending that a size be kept.

The publisher calls `size_report.update` after every finished run. The tab reloads the tables on change. `folder(outputs)` uses the queue's `Results` tables when they hold at least as many runs as the published tables. The publisher exports the local reports first, then renews the indexed copies in `REPORTS` after staging the new reference page.

The filtered status line reports cover cutoff crossings and supplementary findings separately from the governing checks. The two compact audit tables must match the interval, reinforcement, signed peak magnitudes and times. An unmatched audit remains visible. The seven original intervals have separate evidence in Review 63.

## Whole sections

`Sections.csv` has two rows for each run, written by [real_sections.py](../../../validation/20261231_FINAL_RUNS/real_sections.py). Both use saved samples with all forces of the same moment, and both are for information.

* `wall_section`: axial force and bending of a pier against the strength of concrete, bars and plate together. Plane sections, edge strain 0.003 and the stress block of ACI 318-25 §22.2.2, pp. 439–440. Wall ends use their own confined strength inside the hoops, cover and web 36 MPa, bars 550 MPa. `use` has the plate at 1.1 Fy = 379.5 MPa, and the columns with 345 have it at the strength of the model. Steel has 200,000 MPa. The curve is `section58.wall_curve`, shared with Forms 46 and 47. The ratio is measured along the line from the origin to the point of axial force and moment. `beside` is the plate alone (`wall_steel_plates.elastic_use`). Bending about the weak axis is not included.
* `coupling_signed`: (|V| + 2 |M| / l + tension × tan α) / (2 As fy sin α). `beside` counts compression like tension, as `saved_evidence._beam_envelopes` does.

`sections` gives the highest value of all runs beside the earlier one. For a wall the value at 345 MPa leads, and `expected` holds the one at 379.5 MPa. The form shows the value of the run under a marked plate or coupling beam comparison. Excel has the sheet **Whole sections**, and Word and the page have a small table.

`SETS` lists the three words of Response.csv: `earlier`, `new` and `paired`. The form shows `new` as **latest**. See [paired bars](../../../validation/20270102_PAIR_BARS/README.md).
