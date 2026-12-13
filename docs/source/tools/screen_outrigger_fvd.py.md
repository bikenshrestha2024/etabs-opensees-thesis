# Storey 13 damper and cap review

[Source](../../../tools/screen_outrigger_fvd.py) · [Placement](../components/sections/fvd_placement.py.md) · [Prior inputs](../../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md) · [Cycle targets](../../../LITERATURE/THESIS_VALUE_RECHECK.md#storey-13-fvd)

Run in a dedicated process with OpenSeesPy, SciPy, NumPy and openpyxl. The script wipes the OpenSees domain. Choose a new private output directory. Add `--model-folder CASE` to bind the workbook to a converted export. Without it only bay proposals are available.

```sh
python tools/screen_outrigger_fvd.py "FVD Placement.xlsx" PRIVATE_SCREEN
```

Read Placement.json for the geometry status and Screen.json for the assumptions, full references, input hashes, and comparison results. Window.csv contains signed link forces in kN, terminal and piston displacements in mm, and terminal velocity in m/s. NLTHA_JSON_Review.xlsx exposes the JSON fields for review.

## Reproducing the comparison

Use the prior rounded periods, terminal amplitudes and pure-dashpot targets. Solve a periodic Maxwell link under harmonic end displacement. Integrate heat over the settled cycle. With terminal amplitude A in metres and work W in kN·m, the path length 4A gives the lower bound W/(4A) on peak absolute force in kN. The historical target would require at least 4.58 MN in X and 9.97 MN in Y per diagonal. Review that target and the load path first. Dividing by the per-unit cycle heat and rounding up assumes identical parallel units at unchanged motion. It provides no project device count.

Use the complete [Özkaya and Gürbüz assembly, Table 6, printed p. 4388, PDF p. 12](https://doi.org/10.1007/s10518-026-02428-6) for comparison. The registered card supplies K in kN/m, Cd in kN/(m/s)^α and the exponent together. The force rating belongs only to that assembly. For series mechanics see [Chalarca, Filiatrault and Perrone, Eqs. 1–2 and Fig. 2](https://doi.org/10.1016/j.istruc.2022.06.051). Other historical method locators are in Screen.json and the linked recheck. Unrecorded locators need primary-source review.

For each period, use a linear oscillator with 2.5% damping as a screening assumption. Divide the historical terminal amplitude by the larger oscillator displacement peak over both complete registered Kobe components at 0.01 s. Apply that ratio to the separate oscillator response for each component. This prescribed terminal motion has no feedback into the building. It cannot recover the original modal histories. Confirm the oscillator against a separate unit mass. Run from rest to 3 s and report 2–3 s inclusive. Compare NormDispIncr 1e-6 and 1e-7 at 0.005 s and halve the step at 1e-7. Compare the complete 0–3 s signed force with independent integration, normalized by peak force. These isolated comparisons cannot establish convergence of a nonlinear frame, wall or joint.
