# Retained R90 damper sizing

[Study comparison](../../../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Review.html) · [Reader](../../../../components/sections/retained_fvd.py) · [Tests](../../../../tests/test_damper_sizing.py)

## Open and repeat

In the main GUI, choose the saved parent **Common480_SHS350x16_R90x14** once. The selection is local to the Windows account. Click M0 through M6 for one model, or **M0–M6 ESM / MRSM** for all seven. The **R90 · Cd 5200** button opens the fixed comparison. **Last saved review** opens the live recorder dashboard. Check the run names whenever the two summaries differ.

For either edition use **Studio · Py** or **Studio · Tcl**, or open the matching project launcher ending in `.cmd`. In **Direct OpenSeesPy**, select the layout and the linear stages. The native projects show review geometry and device cards. The linked solver uses the saved assembly and original analysis settings. Opening the bare project in a stock executable omits the linked controls.

From the repository and the configured conda environment, the equivalent commands are

```powershell
python -m components.model.common_sections "$study"
python -m components.model.run_all_checks "$study" --linear-layouts --dry-run --update-case-code
python -m components.model.run_all_checks "$study" --linear-layouts --update-case-code
python -m components.model.linear_layout_matrix "$study" --reports
python -m components.ui.opensees_studio_run_all "$study"
```

Set `$study` to the directory containing M0 through M6. The full run archives and refreshes older case code. Use an idle copy for a rerun while a different worker owns an export. The repository contains the summary, code and sizing reports. The private assemblies, motions and native projects stay on the study computer.

## Reading the comparison

* M0, M1, M3 and M5 have no FVDs. M2 and M4 each have 20 legs at storey 13. M6 has 20 there and another 20 at storey 25. Every leg uses Cd 5,200 kN(s/m)^0.4, α 0.4 and K 362,478.461 kN/m. [OpenSeesPy ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) documents the spring and dashpot in series.
* The direct linear models omit the replaced brace stiffness, keep the host mass and take no viscous credit. The linear CSV identifies the seismic coefficient separately from damper Cd. ULS ESM is comparative. MRSM governs. Annex B and IS shear sensitivities stay separate.
* The sizing workbook covers the three damped models. Use **Linear_M0_M6.csv** for the seven-layout response. **Sweep.csv** contains the coarse parameter study. For Cd 5,200 the force and travel in **Envelope.csv** include the finer time step. Independent maxima can have different governing events. The 3,000 kN and 125 mm assumed ratings, connections, fabrication and nonlinear building response require separate verification.
* The 90 × 14 mm trials differ from the A480 exterior extension study. No old anchorage or nonlinear result transfers automatically. The rib calculation uses four centred rectangular flats, adds their area and second moment, and retains the closed tube torsion constant. The saved sizing uses buckling imperfection factor 0.34 as a research assumption for welded ribs.
* The selection table binds model, configuration and load audit by SHA-256. A further checksum covers the ordered proposed legs with their hosts, nodes, axes and individual parameters. Preserve historical design logs and sizing receipts. The retained envelope is applied once during reporting. The historical reduced grid remains available for other studies. The selected model and new ledger must be reviewed together when changing the schedule.

## Member review for this snapshot

[Flagged columns](../../../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Member_flags.csv) · [Counts by layout and method](../../../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Member_summary.csv)

The [M5 linear replay](../nbc105/r90_columns.py.md) keeps the original amplified bending flags beside the revision. The revised MRSM use is 0.316 ordinary and 0.987 under the full brace multiplier. Full Annex B ESM still reaches 1.802. In the linear CSV the ULS counts repeat on each directional row of a layout. Use the counts by method for totals. SLS results cover response only. For an updated study use the live recorder dashboard. Keep the published R90 review as a dated reference.

## Layouts with the current common sections, 26 December 2026

`selection` belongs to the retained study only, because its tables hold results of that study. `study_layout` also accepts every other study whose layouts have the [current common sections](../model/common_sections.py.md). It gives the hashes, the number of active steel braces and the number of dampers, taken from the saved model and its damper review. Both Studios, the standalone scripts and the mesh check use `study_layout`, so a new study needs no entry in a table. A damped layout without a current damper review gets nothing.


## P28 study access

The current reference uses 84 × 15 mm ribs. The original R90 P28 input is eligible for study display only when its model, configuration and applicable device review match the pinned identities. It stays classified as a previous section set. This route grants no damper acceptance or access to a different model’s archived sizing. See [the CHS study](../../../validation/P28_MOVE.md).

The retained dampers belong to an older building. The module reads it as an archive and does not size the current one.
