# Damper size on the present buildings

[Source](../../../../components/sections/fvd_building_sizing.py) · [Test](../../tests/test_fvd_building_sizing.py.md) · [Rating and margins](damper_sizing.py.md) · [Common sections](../model/common_sections.py.md)

Finds one fluid viscous damper that works in M2, M4 and M6 with the present common sections. It also gives the elastic response of all seven layouts, so the effect of the dampers can be compared. It writes a workbook, a table, figures and a Word report.

```powershell
python -m components.sections.fvd_building_sizing "<folder with M0 to M6>"
```

The report goes to `REPORTS/ALL_LAYOUTS/FVD_SIZING` beside the layouts. The saved modes stay in `FVD_Sizing/Modes`. In the GUI and both Studios use **Damped NLTHA → Size dampers**.

## Depth650 input check

For `Depth650_4000` and Trial 3, the first elastic sizing sweep can use the inactive proposal when the linked sizing grid is empty. The proposed values per leg are Cd = 5,200 kN(s/m)^0.4, α = 0.4, K = 362,478.461044 kN/m and zero gap. These are the current project assumptions. The sweep varies Cd and keeps K and α fixed.

`sizing_links` checks the model and configuration identity, named layout, selected card, leg parameters and one distinct steel brace per damper. Each foot and V apex must match the layout, storey, bay and source frame in `Build/LegsM2M4M6.csv`. A diagonal brace can have a different upper endpoint from its replacement damper. M2 and M4 each have 20 legs, M6 has 40, and the other layouts have none.

Reusing a saved Depth650 basis requires the same model and configuration hashes, layout, ordered links, host count and 96 mode columns. The sizing calculation leaves the proposal and eligibility grid unchanged. A nonempty grid follows the existing device selection rule. Full nonlinear histories still require an eligible size. No physical qualification follows from this numerical sweep.

## Method

1. Build each saved layout with 32 supports, cracked members at ULS and P-Delta. Take out the steel braces at the places of the dampers. Apply the seismic gravity load of NBC 105:2025 §5.2, p. 30, and hold it.
2. Find 96 vibration modes. They must hold at least 90% of the mass in X and Y. The modes are saved with the hash of the model and refused for another model.
3. Run the eight registered pairs over their full length, both components together, in both orientations. Each leg follows F = Cd v^α in series with the stiffness K. The equations are solved step by step with 2.5% damping in every mode. An energy balance check stops a run whose step is too long.
4. Repeat with 0.85, 1.00 and 1.15 times Cd for every tested size.
5. Take the largest force and stroke of all runs, add the margins of [damper_sizing](damper_sizing.py.md) and compare with the assumed rating of 3,000 kN and 125 mm.
6. A size must pass in all three layouts. The present size stays when it passes. The report names the passing size with the smallest drift.

NBC 105:2025 §9.3.3, p. 47, uses the mean of more than seven records for members. The code has no rule for dampers, so this sizing takes the largest record. The table also gives the mean drift.

## Check of the method

- The response agrees within 0.2% with an independent solution of the same equations in a test.
- The full elastic building of M2 was also solved step by step with the same dampers. Over the first 3.6 s of Northridge the floor movements agree within 2%. The method of this page gives 0.5% more damper force and 4% more stroke.

## Limits

Beams, columns, walls and the remaining braces stay elastic here. Yielding changes the motion, so the nonlinear building runs must confirm the size. The sheet **Trials** lists them. The margins and the rating are project assumptions, and a maker must confirm them. Temperature, fatigue, pins, clevises, gusset plates and the anchorage are not covered.

## Sources

- NBC 105:2025: §5.2 p. 30, §8.1.1.3 p. 42, §9.3 pp. 45–48.
- S. Akcelyan, D. G. Lignos and T. Hikino, *Adaptive numerical method algorithms for nonlinear viscous and bilinear oil damper models subjected to dynamic loading*, Soil Dynamics and Earthquake Engineering 113 (2018) 488–502, [doi:10.1016/j.soildyn.2018.06.021](https://doi.org/10.1016/j.soildyn.2018.06.021).
- BSSC for FEMA, *2015 NEHRP Recommended Seismic Provisions*, §18.2.4.6, p. 126, for the idea of a 30% margin on speed. It is not an adopted design code here.

The study must be the current building of [common sections](../model/common_sections.py.md). Another one is refused.
