# Additional reference review
Four supplied papers inspected. Source_Cards.json records scope, page/table locations and the explicit Steel02 analytical parameters from Terzic-Stojadinovic Table 3. Paper values remain specimen-specific. No building configuration or readiness approval was changed.

Recommended order: reproduce the Terzic material coupon and concrete envelope with measured specimen properties; use Mander/Scott matching confinement experiments for envelope validation; add Sarkar-Dasgupta Concrete02 sensitivity comparison; then validate members and the separate nonplanar wall model. Use independent loading/test evidence after calibration. Graph digitization, complete specimen cards and native reproduction are not completed by this reference review.


## Reproduce the published analytical card

Open Module 10, choose **M30-M45 / Fe415-Fe550 cards + sources**, then
select **Published Steel02 specimen card**. The six Steel02 values in the
[reference card](Source_Cards.json) are the Table 3 analytical parameters.
The Table 2 measured strength is a separate observation. Supply the measured
strain CSV in original order to compare against the corresponding experiment.
The built-in strain sequence is suitable for a software replay.
[Module 10 guide](../docs/programs/06_MATERIAL_DEVICE_VALIDATION.md)

Each fresh grade-curve directory contains the input and launcher log plus
the following outputs when publication succeeds.

| File | Contents |
| --- | --- |
| `cyclic.csv` | Ordered strain, stress and tangent for playback |
| `cyclic.png` | Plot of the same response |
| `Material_Curve_V151.xlsx` | Curve, MPa conversion formulas, chart, parameters and references |
| `card.json` | Supplied card, completion status and SHA-256 of the three output files |

Check `card.json` and its recorded hashes before comparing saved curves.
If publishing stops before the card appears, use the log to diagnose the
attempt and choose a fresh directory for the rerun. Completion records the
supplied-parameter curve. Experimental calibration and building transfer
require separate evidence.
[Output contract](../docs/source/components/validation/grade_cards.py.md)
