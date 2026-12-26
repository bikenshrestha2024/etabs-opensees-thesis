# Common bars for M0 to M6

[Source](../../../../components/nbc105/common_design.py) · [Test](../../tests/test_common_design.py.md) · [Bar design of one layout](reinforcement_design.py.md) · [Combination check](combination_checks.py.md) · [Elastic member check](../linear_time_history/member_check.py.md)

Gives every beam zone, column storey, wall pier and coupling beam the same bars in all layouts. The layouts then differ only by their outriggers, so their results can be compared directly.

```powershell
python -m components.nbc105.common_design "<folder that holds M0 to M6>"
```

The button **Same bars M0–M6** in the damped outrigger form does the same. It then checks every layout and writes the [Excel and Word report](common_design_report.py.md), like `--report`.

## How the bars are chosen

1. The saved forces of every layout are read, with the frame-alone cases (NBC 105:2025 §1.3, printed p. 3) and the brace factors of that layout (Annex B §6.2, printed p. 94).
2. `combine` checks that nodes, beams, columns and walls are the same pieces with the same sizes. A difference stops the design.
3. All load combinations of all layouts (§3.6.1, printed pp. 19–20) become one list. The bar rules of Annex A §§4–5, printed pp. 60–80, run once on this list. The strong-column rule, the hoops of yielding beams and the joint check therefore use the common bars too.
4. The wall piers also follow the elastic time histories of every layout where they are saved (§8.1.3, printed pp. 42–43).
5. All shear walls get one bar setup, `SAME_WALL_BARS` in the [bar design](reinforcement_design.py.md#one-bar-setup-for-all-shear-walls-25-december-2026). Every pier is still checked with the forces of all layouts, and a pier that needs more is named. `design_members(..., wall_bars=None)` gives each pier its own smallest bars again.
6. The same members are written into each layout. Slabs, steel braces and dampers are checked with the loads of their own layout. The brace and damper sizes are already the same everywhere.

The raised force beside a brace acts only in the combinations of the layout that has this brace.

## Reading the result

- Every layout gets its own `REINFORCEMENT_DESIGN/<time>` folder with the same time stamp. `common_bars` in the design file lists the layouts.
- Forces, uses and governing cases in the design file are the largest of all layouts. The case starts with the layout, for example `M5 MRSM_ULS_…`. The forces in `Member_Design_Table.csv` are those of the layout itself.
- The use of a member in its own layout comes from the [combination check](combination_checks.py.md).
- The line *Members not satisfied* counts the common concrete members and the steel braces of every layout. Until 25 December 2026 it left the braces out.
- `different_bars` compares saved designs. The [check table](case_check.py.md) shows the result as *Sizes and bars of M0 to M6* and marks it `REVIEW` when they differ.

## Limits

- The common bars are heavier than one layout alone would need, and the walls hold more steel than each pier needs alone. The steel weight is therefore not a measure of the outrigger benefit.
- A bar design of a single layout made later is newer and would be used again. Run the common design after every such design.

The [wall plates](../nonlinear_time_history/wall_steel_plates.py.md) must have the same thickness in every layout. If one layout differs, the common design stops and names it.
