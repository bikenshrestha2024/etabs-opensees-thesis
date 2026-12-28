# Sizing schedule of all layouts

The steel schedule reports V and inverted V orientations from the individual recorder tags. Neither describes the damper orientation.

The brace review count uses the assembled layout in each design. Inverted V legs have no X lower bound. Beams and columns beside braces are designed with a raised earthquake part, limited to the brace strength (Annex B §§6.1–6.2, printed pp. 93–94). The use at the full 2.75 is a review value. Read [AdjacentCapacity and TrialBars](../model/core_review.py.md) beside it.

[Source](../../../../components/nbc105/sizing_schedule.py) · [Test](../../tests/test_sizing_schedule.py.md) · [Load combination check](combination_checks.py.md) · [Reports folder](../validation/report_folder.py.md)

Writes one Excel and one Word file with the sizes by storey, the steel, the result of every load combination and the drift of M0 to M6.

```powershell
python -m components.nbc105.sizing_schedule "<folder with M0-M6>" --compare "Present=<another folder with M0-M6>"
```

In the GUI and both Studios open **Run all checks** and press **Sizes and load combinations · Excel + Word**. The files are saved in `Sizing_schedule/<time>` beside the layouts and copied to `REPORTS`.

| Sheet | Content |
|---|---|
| Result | combinations passed, highest use and largest drift of each layout at ULS and SLS |
| Sizes by storey | columns, beams, slab, walls, coupling beams, braces and dampers of storeys 1 to 25 |
| Materials | concrete grade of each member group and the steel strengths; a layout with its own grade is named |
| Concrete strengths | cube, design, unconfined and confined strength and strain of every member type, from [member strengths](member_strengths.py.md) |
| Moment strengths | governing beam and column bent in OpenSees with plain and with confined concrete |
| Steel by storey | for every size, the bars of the member with the most steel, and the highest use |
| Members | forces, clear cover, steel area and percentage of the governing member of each storey, from the [member table](member_design_table.py.md) |
| Load combinations | every saved case and member group |
| Use by storey | governing member and combination |
| Drift | static and spectrum drift of each storey against 0.025 (ULS) and 0.006 (SLS), §5.5.3, printed p. 37 |
| Dampers | place, Cd, α and stiffness of each FVD leg |
| Slabs | governing floor panel of each size with its deflection and frequency, from [slab design](slab_design.py.md) |
| Damper sizing | force and stroke of the dampers against their rating, from [damper sizing](../sections/damper_sizing.py.md) |
| Size comparison | the same elements in other size sets |

A concrete size that differs between layouts is written with the layout names, and the first lines of the report say so. Braces and dampers belong to their layout, so they are always named.

## Walls with openings

NBC 105:2025 Annex A §5.1(3), printed p. 76, asks for a wall length of at least four times the thickness. It does not say whether a wall with an opening counts as one wall or as separate piers. §5.6(1), printed p. 79, speaks of a wall with openings and asks for the shear check on the planes through them. Piers joined above the doors therefore count as one wall, 12 m long in X. The coupling beam is only the part above a door, so it has its own table with clear span, depth, width and the piers it joins. The shear check stays on each pier. The ratio of a single pier is listed for review.

## Limits

- The schedule reads saved results. It starts no solver. It repeats the combination check when the saved one belongs to an older design.
- A missing result is `NOT RUN`, never `PASS`.
- `REVIEW` means that every force and drift check passes and a separate rule is open. The first lines of the report name the layouts and the rule, such as the brace slenderness of Annex B §6.1.1, printed p. 93.
- Force and stroke of the dampers come from a nonlinear run and are in the [run report](../nonlinear_time_history/run_report.py.md).
- The results are linear. A pier can reach a higher shear in a nonlinear run. Research output, not a design approval.

## Force checks and open details

The 49 numerical files per layout appear as 17 ULS rows and eight SLS rows per active group. Each signed pair shares one envelope. Separate gravity contributes one ULS case. The Result sheet counts paired force checks. REVIEW means the force and drift checks cleared but a geometry, X-brace or other design issue remains. Short pier and steel counts describe physical sizes and repeat on both lines. NOT RUN marks missing coverage. See the companion recorder report for the independent ULS MRSM and ESM designs and the conditional brace checks. The combined schedule uses one reinforcement design across both methods and states for each layout.

## Inverted-V centre wall study

Use `--grade-review` on a study with all 49 signed load cases per layout. The report separates the saved paired checks from the full 2.75 E force sensitivity. It checks diagonal area using N, V and M on the same cut, then searches for one 26° trial cage per storey across layouts. Fit means a rectangular envelope only. The ESM rotation column reports the peak absolute P-Delta diaphragm rotation. See the [trial assumptions and results](../../../../REPORTS/STUDIES/Market_sections/README.md).

## Exported-size control and coupling check

Coupling_schedule.csv holds the same one-per-storey candidates as the Diagonal fit sheet. NBC Annex A Table 4.3, p.74 gives 45, 40 and 36 diameters in M30, M35 and M40+ for Fe500. Apply §5.5(3), p.79 once. Split a shared seat at mid-length. A positive roof excess means straight continuation cannot fit a flush roof termination even if bar radii are ignored.

NBC 105:2025 Annex A section 5, printed pp.76-80. The Wall clauses sheet separates the connected wall ratio from the pier ratio, checks two-face scheduled web steel, spacing, longitudinal diameter, shear, boundary, bending and construction joint values, and leaves detailing for review. Test incomplete schedules and the distinction between geometry and force flags. See REPORTS/STUDIES/Market_sections/Wall_section5.csv.

A wall with a steel plate is written as `600 with 25 steel plate`. A layout with another plate counts as a different size. See the guide of the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md).
