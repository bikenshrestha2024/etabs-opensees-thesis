# 47 NBC 105 Calculation Book

Use **47 NBC calculations** in [Form 46](MAIN_NLTHA_RUN.md), the Studio workflow list or `47 NBC CALCULATION BOOK.cmd`. This read-only window starts with the published M0 member limits. **Reload** refreshes the tables from the published files. It has no queue or solver commands. The Office buttons open the indexed edition. A newer published run may appear in the interactive tables before the next Office edition.

## How to read Form 46

D/C answers one question for one action, one definition of demand and one capacity or deformation limit. A ratio at or below one is useful if both operands, load history and performance objective are valid. The green rows in Form 46 show that project check. The overall decision stays open until the record set, force paths, cyclic capacities, failure modes and devices have been verified.

1. Choose a layout and **Member limits**. Filter by installed bar schedule. **Original** uses four legs in the affected zones, **Earlier** uses six, **Line bars** continues bars along a grid line and **Paired** adds bars beside openings and strengthens selected receiver beams. The original summary combined both older schedules. **NLTHA windows** retains both the published label and the verified schedule hash. A new unverified window stays outside schedule peaks until matched.
2. In **NLTHA windows**, inspect duration and independent review. In **NLTHA checks**, select the interval and read demand, limit, unit and arithmetic. A normalized demand divided by one only checks the reported ratio. A blank operand precludes even that check. Time labels are local to the window unless marked otherwise.
3. Filter **Native strains** by region and interval for separate cover, core, web and boundary ratios from the Form 46 archive. Use **References** and **Transfer review** to distinguish onset of yielding or buckling from limits on transfer, deformation, cyclic degradation, stability and connections. Region peaks can occur at different times and locations.
4. Review **Motion coverage**, **Drift and shear**, **FVD demand** and **Acceptance guide**. Use Form 46 for the underlying time histories. Distinguish peak interval drift from settled residual drift. Confirm full-duration, appropriately selected and scaled pairs, both axis assignments, the time step and record-set statistic. Retain the NBC minimum forces for controlled buildings.
5. For a damper, check the element force and the spring and dashpot in series. Speed of the assembly differs from dashpot speed. Confirm device qualification, temperature, cumulative energy, stroke and support capacity using the supplier's tested envelope.

### Identify the reinforcement for a run

Filter **Run plan** by layout, interval and planned bars. The assignment depends on the individual run. For Hector Mine XY part 2, M0–M3 use Line bars and M4–M6 use Paired. A blank order marks an original interval outside the main queue. **Plan only** means no response has been published here. The run may already be in progress. **Installed** means the archived reinforcement matches the job. Only verified installations contribute to schedule peaks. A blank peak leaves the comparison open.

Compare **Analysis settings** for the two designs. Check the model and reinforcement file prefixes against **Run plan** and the setup and table hashes in **NLTHA windows**. The original jobs have no queue setup hash. The published settings give design prefixes only for Line bars and Paired. See chapter 8 in Word for the counts and file prefixes.

### Read the section checks

In **Section comparisons**, choose one action. The wall force sign is positive in compression. The coupling beam sign is positive in tension. Each peak has its own forces, member and clock. The earlier reference and independent transfer peak can come from different samples. The wall transfer review uses all saved cuts. For the beam, the signed calculation adds only the tensile axial component. Check the compression path and anchorage even with low hinge rotation.

In **Wall envelopes**, compare the three whole-pier N–M peaks at corrected E = 200,000 MPa. The model plate yields at 345 MPa. The 379.5 and 310.5 MPa inputs are sensitivity cases. The legacy value used the wrong modulus units. V is displayed for context. Check shear, plate interaction and interface transfer separately. A pending section or schedule stays outside the corresponding comparison groups.

## Trace the linear calculations

Select the table, axis, state and eccentricity where available. Click a row for full text and select a numeric field to redraw the chart. Scroll horizontally for additional columns.

| Start here | Follow the calculation |
|---|---|
| Calculation audit | Review the 12 combinations per layout. Inspect differences beyond 0.001 kN or 0.000001 for periods in seconds and factors. These tolerances check arithmetic only. Each row repeats the same full gravity and active weight for that layout. |
| System benchmark | Compare Table 5-2 rows 20 and 10 with identical weight, period and spectrum. The chart compares dual and wall system force coefficients through the ESM base shear. Confirm independent frame capacity before relying on the dual classification. Leave history results unchanged. |
| Gravity and Load combinations | Trace each applied coefficient through total reaction and equilibrium. Retain full gravity and seismic preload separately. |
| Load breakdown, Seismic weights and Weight totals | Compare the gravity allocation with the active mass. Account for storage, roof and restrained levels before converting weight into mass. |
| Wall areas, Empirical periods and Period basis | Check effective wall grouping and opening deductions. Review the alternative empirical classes and the selected coefficient. |
| Rayleigh steps and Rayleigh totals | Use all 25 static displacements in metres, floor forces and weights. Compare the reconstructed and saved periods before applying the cap. This is a period calculation, distinct from Rayleigh damping. |
| Periods and Stiffness basis | Compare empirical, capped, adopted and modal values for ULS and SLS in each direction. |
| ESM factors and ESM storeys | Follow the site spectrum and system factors to base shear, height exponent, distribution, storey shear and amplified drift. This tower uses ULS ESM for comparison and MRSM force scaling. |
| MRSM modes, MRSM scaling and MRSM storeys | Check modal participation, the 90% cutoff, CQC, both signs of eccentricity, force-only scaling and drift. Review flagged mode shapes and the 33 Hz rule. |
| Method checks and Linear checks | Inspect the source of each assumption and the saved peak by method and family. Confirm the system classification and the independent frame share. |

The model uses M45 cube strength throughout. The project's unconfined cylinder input is 36 MPa. Cover and web concrete use the unconfined law. Frame cores and confined wall ends use their assigned confined laws. The gross axial screen uses its stated nominal equation. A confinement enhancement for one zone cannot be applied to the whole section.

**Studio Py**, **Studio Tcl** and **Revit IFC** reveal hash-matched local model files for the selected layout. These are inspection links. Results remain in the analysis reports. Opening the book leaves existing geometry, models and runs unchanged.

See the [evidence and sources](../validation/20270102_NBC_BOOK/README.md), [Excel workbook](../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NBC_BOOK/NBC_105_Calculations_M0-M6.xlsx) and [Word review](../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/NBC_BOOK/NBC_105_Calculations_M0-M6.docx).
