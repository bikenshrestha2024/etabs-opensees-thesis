# Sizing schedule of all layouts

The steel schedule reports V and inverted V orientations from the individual recorder tags. Neither describes the damper orientation.

The brace review count uses the assembled layout in each design. Inverted V legs have no X lower bound. A pass in the ordinary schedule excludes the additional Annex B §6.2 action combinations. Read [AdjacentCapacity and TrialBars](../model/core_review.py.md) beside it.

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
| Steel by storey | for every size, the bars of the member with the most steel, and the highest use |
| Load combinations | every saved case and member group |
| Use by storey | governing member and combination |
| Drift | static and spectrum drift of each storey against 0.025 (ULS) and 0.006 (SLS), §5.5.3, printed p. 37 |
| Dampers | place, Cd, α and stiffness of each FVD leg |
| Size comparison | the same elements in other size sets |

A concrete size that differs between layouts is written with the layout names, and the first lines of the report say so. Braces and dampers belong to their layout, so they are always named.

## Wall piers beside openings

NBC 105:2025 Annex A §5.1(3), printed p. 76, asks for a wall length of at least four times the thickness. It does not say whether a wall with an opening counts as one wall or as separate piers. §5.6(1), printed p. 79, asks for the shear check on the planes through the openings. The schedule uses the stricter reading and compares the length of each pier.

## Limits

- The schedule reads saved results. It starts no solver. It repeats the combination check when the saved one belongs to an older design.
- A missing result is `NOT RUN`, never `PASS`.
- `REVIEW` means that every force and drift check passes and a separate rule is open. The first lines of the report name the layouts and the rule, such as the brace slenderness of Annex B §6.1.1, printed p. 93.
- Force and stroke of the dampers come from a nonlinear run and are in the [run report](../nonlinear_time_history/run_report.py.md).
- The results are linear. A pier can reach a higher shear in a nonlinear run. Research output, not a design approval.

## Force checks and open details

The 49 numerical files per layout appear as 17 ULS rows and eight SLS rows per active group. Each signed pair shares one envelope. Separate gravity contributes one ULS case. The Result sheet counts paired force checks. REVIEW means the force and drift checks cleared but a geometry, X-brace or other design issue remains. Short pier and steel counts describe physical sizes and repeat on both lines. NOT RUN marks missing coverage. See the companion recorder report for the independent ULS MRSM and ESM designs and the conditional brace checks. The combined schedule uses one reinforcement design across both methods and states for each layout.
