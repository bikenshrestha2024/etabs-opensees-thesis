# 46 Main NLTHA run

Open **NLTHA acceptance → M0 comparison** or use the same button in **47 NBC calculations**. The [comparison report](../validation/20261231_FINAL_RUNS/QuickResults/Sizes/Layout_Comparison.md) separates directional changes from the larger X/Y response. Start with Eligibility, then compare M1, M3 and M5 with their damped alternatives M2, M4 and M6. See [measurement definitions and independent checks](../source/components/ui/matched62.py.md). The historical 55-window audit and NBC book keep their original scope. The shared comparison includes the sixth complete interval and the separate Audit 56 table.

One form for the nonlinear time history analysis of the final building, M0 to M6. It shows the queue, the members with their bars, the results and every check with its clause.

## Start

Choose **NLTHA acceptance → Building review** to compare project ratios and separate reference flags. The 55-window edition includes 41 detailed intervals and 14 later reviews. Open **Calculation audit** to check published values and underlying evidence by action. Use **Plate full shear** for simultaneous forces. Use **Wall envelopes** for the 345 MPa plate basis and the two sensitivity cases. **Signed transfer** shows the tensile axial contribution and the separate absolute axial force peak. Copy a row for full precision. A missing review needs new evidence. The project limit alone cannot approve the design.

For the fixed-size review open **NLTHA acceptance** and choose **Cover response** or **Beam routing** for beam 321. Use **Net RC shear**, **Shear transfer**, **Plate interaction** and **Plate restraint** to distinguish recorded pier actions from proposed load paths. **Diagonal equilibrium** and **Cage fit** keep hinge rotation separate from transfer. **Brace cycles**, **Taylor 20870** and **Window stability** show the qualification limits. Page through large tables or enter an exact ID. Clear the field to restore the full list. Studies preserve the installed dimensions. The Excel workbook and Word pages 9–14 use the same 55 saved windows.

Open **NLTHA acceptance** for the [saved nonlinear review](../validation/20270102_FORM46/README.md). Decision shows which project checks govern. Independent review and References give the separate transfer, material and qualification questions. The two historic schedules appear together under earlier bars. Installed schedule distinguishes their storey 13 hoops.

Choose **Assessment overview** for seven member groups and the building. Select **Member assessment** to filter by member, layout, interval and reinforcement. Compare project D/C, independent reference ratio, recorded demand and native D/C in separate columns. Word page 6 and the corresponding workbook sheets cover 41 reviewed windows.

Choose **Native strains** for the separate confined core, cover, wall boundary and web peaks across 55 short windows. Under **Frame fibres**, select a layout or enter an exact frame ID. The arrows page through 600 rows at a time. For example, filter M1 to beam 321 to inspect the cover exceedance in Northridge XY. **Window verification** gives the hinge onset, panel mapping and end kinetic energy. **Joint layer fit**, **Boundary ties**, **Connection studies**, **Brace excursion** and **FVD verification** identify unresolved checks and assumptions. See Word pages 7–8.

Select Frame detailing, Wall detailing, Coupling detailing or Braces and FVDs to see the Paired schedule by layout. Opening review combines the original 41 windows. The four additional Hector Mine windows are in **New pier checks** and **New coupling checks**. Refresh checks for new summaries. Excel and Word open the indexed edition. **Awaiting saved review** means the complete assessment remains pending. Only runs present in the individual evidence tables have those checks.

Use [47 NBC 105 Calculation Book](NBC_CALCULATION_BOOK.md) from the monitor to trace the checks and see the linear calculations. In Member review, PASS applies to the named short-window D/C screen. The amber DESIGN OPEN heading preserves the need for full records, detailing, transfer and qualification evidence.

Double-click **46 MAIN NLTHA RUN.cmd** in the project folder. **Live NLTHA trials.cmd** opens the same form. In a terminal, with the Python environment that holds OpenSeesPy:

```powershell
python 46_MAIN_NLTHA_RUN.py
```

In either Studio, open the page **Numbered operations** and choose module 46, or press **Live trials & sizes**.

Add the folder with the saved runs when it is not found by itself. `--list` prints the runs without a window.

Opening or closing the form does not start or stop an earthquake run.

Only one form stays open. A new start closes the forms of earlier starts, which could still run an earlier program. When the program is updated while the form is open, a red line says so, and **Open the new one** changes to it. A form inside a Studio stays open.

## Tabs

Three rows group Analysis, Checks and Trials. Narrow windows wrap the labels. Arrow keys, Home and End move between pages. In Checks, **NLTHA acceptance** opens **Building review**. Use **Transfer by schedule** for separate envelopes, then select a run in the detailed tables. Page 13 of the Word report covers the latest damped layouts. Open **47 NBC calculations** for the linear cases and the saved interval cross-check.

| Tab | Shows |
| --- | --- |
| [Run queue](../source/components/ui/run_queue.py.md) | All 133 runs: order, state, bars, time left, highest D/C ratio, both records and the data of the chosen run. Start, hold, pause and order |
| [Members](../source/components/ui/member_details_tab.py.md) | Strengths, cover, bars, section, side view, 3D bars, stress and strain, hysteresis |
| [Results](../source/components/ui/size_results.py.md) | D/C ratios, drift, top displacement, base shear, and the decision about each size. Gravity, ESM, MRSM and NLTHA also apart |
| [NLTHA curves and values](../source/components/ui/response_curves.py.md) | 31 curves and the largest values of one run, the earthquake with its scale factor, M0 to M6 side by side, and the results that codes and papers ask for |
| [NLTHA acceptance](../validation/20270102_FORM46/README.md) | Short-window project ratios, transfer references and evidence still needed for full acceptance |
| [Member review](../source/components/ui/damper_review.py.md#member-review) | PASS or FAIL for each run, and the highest check of every member with its clause |
| [Interaction and joints](../source/components/ui/run_checks.py.md) | Axial force with bending, joints, walls with their steel plates, in all finished runs |
| [Dampers M2 / M4 / M6](../source/components/ui/damper_results.py.md) | Force and stroke of the dampers side by side, hysteresis curves, speed and energy |
| [All running trials](../source/components/ui/trial_comparison.py.md) | Sizes of the running models side by side |
| [Progress and individual sizes](../source/components/ui/trial_sizes.py.md) | Progress of all runs, and sizes and bars of one of them |
| Earlier trials | Closed trials with other sizes, kept as a record |

Every table has filters for layout, earthquake, direction and bars. Some also filter by member, check, storey or result. **Show all** clears them.

## Member checks

Mark a run on any tab and press **Member checks**, or double-click its line. A finished run opens the window with every check, its limit and the clause behind it. A run without a result leads to the finished runs of the same earthquake, with a line that gives its state.

[Clause and source of every check](../source/components/validation/check_sources.py.md)

## Bars

**Line bars** identifies the earlier [continuous bars](../validation/20261231_BEAM_BARS/README.md), stored internally as latest. **Paired** identifies [paired door bars](../validation/20270102_PAIR_BARS/README.md). Hector Mine XY part 2 keeps M0–M3 on their started Line bars and selects Paired for M4–M6. Earlier and Original retain their installed schedules. Check each saved run’s identity.

## Limits

The runs cover the studied interval of each record, in one direction pair, NBC 105:2025 main code §9.3.2.3(c), p. 47. They are research results. A PASS is not a design approval.

## Separate repeat with Paired reinforcement

Under **NLTHA acceptance** select **Paired proof**, **Section replay**, **Replay actions** or **Paired gaps**. Excel and Word from these four tables and Paired estimates open the indexed M0–M6 comparison. See the [method and results](../source/components/ui/matched62.py.md). The first separate proof repeats the same six seconds in M5 Northridge XY. Repeating an interval with different reinforcement does not increase earthquake coverage.
