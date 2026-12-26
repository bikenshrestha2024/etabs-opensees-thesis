# Roof anchorage study

[Open the review](index.html) · [Calculations and references](../../../../../../../docs/source/components/nbc105/p25_roof.py.md) · [Main P25 study](../../README.md)

**All 56 roof ends meet the force and straight development screens. Link geometry and interface detailing remain open.** The 25 mm plate stays outside the opening. The proposed two-leaf arrangement places eight D32 bars in each leaf per diagonal at 7.75°. The outside hoop dimension of 300 mm reaches the minimum indicated by NBC 105:2025 Annex A Fig. 5-1 and the maximum single leg of §4.3 simultaneously. A link with that outer width has no dimension reserve. Crossed link closure and the transition to the plated jamb require a physical detail before use.

| Data | Scope |
|---|---|
| [Forces](Forces.csv) | 1,400 component magnitude envelopes from 25 combinations per end in M0–M6 |
| [End results](Ends.csv) | 56 end checks, with a separate peak for each method and state |
| [Projections](Dimensions.csv) | Four detailing alternatives. All distances in mm |
| [Blocked hoop intervals](Link_windows.csv) | Full-width D8–D16 rectangular links clash at the retained two-leaf axes, even with staggering |
| [Two-leaf roof axes](Bridge_axes.csv) | Proposed 360 straight bar axes per layout in absolute model mm |
| [Single-leaf comparison](Axes.csv) | 128 mm group width, inadequate under the literal drawing check |
| [Shifted two-leaf axes](Shifted_bridge_axes.csv) | Unsolved 2.5 / 3 / 2.5 m pier geometry with different bar sizes |
| [Shifted single-leaf comparison](Shifted_axes.csv) | 134 mm group width, inadequate under the literal drawing check |

The axis files are mutually exclusive. The bars shown omit hooks, hoops, studs, web and slab steel. Use only one detailing trial at a time. The changed opening locations have no matched force results here. None of these proposals modifies an OpenSees model or records an NLTHA acceptance.

The [D16 crossing sweep](Hoop_sweep.csv) lists the 77 force and geometry candidates remaining from 3,993 angle and row pitch pairs. The crossing margin is an optimistic upper bound. No retained candidate reached 1 mm.
