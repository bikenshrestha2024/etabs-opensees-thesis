# Reinforcement design

The steel design retains the assembled leg pattern in `brace_layout`. Older common-size reports use the original X convention. Rolled SHS capacity uses the existing IS 800:2007 curve a assumption. Check the actual product before relying on that curve. The [separate §6.2 calculation](../model/core_review.py.md) never overwrites these designs.

Before reshaping, the reader checks ordered I+/J−, bottom/top and left/right pairs and verifies subsequent files against the same cuts, including the 1D + 0.5L capacity-design file. Both signs of each selected seismic pair are required. Use [SectionRanges](../model/recorder_audit.py.md) for traceability. Signed bounds do not constitute simultaneous design vectors. The coupling steel calculation compares shear and an equivalent end-moment shear. Check axial interaction, out-of-plane actions, torsion and anchorage independently. Review the wall boundary and confinement decisions before nonlinear use.

[Source](../../../../components/nbc105/reinforcement_design.py) · [Section rules](rc_section_design.py.md) · [Wall forces](wall_section_actions.py.md) · [Use in the nonlinear model](../nonlinear_time_history/designed_reinforcement.py.md) · [Check table](case_check.py.md)

Chooses bars and hoops for every beam zone, column storey, wall pier and coupling beam from the saved ULS and SLS combinations. It also checks joints and steel braces.

```powershell
python -m components.nbc105.reinforcement_design "<export>"
```

Run the load combinations of both limit states first, or use **Run all checks**, which does both.

- **Demand.** 1.2D + 1.5L, and the static and response-spectrum combinations of ULS and SLS. The spectrum forces are scaled to the static base shear. N, V, M and T are taken together at each end. Spectrum values have no sign, so every sign set is tried. `--spectrum-only` leaves the static cases out.
- **Capacity design.** Beam and column shear come from the bending strength of the chosen bars at 1.4, with the gravity shear of 1.0D + 0.5L.
- **Materials.** Concrete grade of the export and Fe500.
- **Result.** `Reinforcement_Design.json`, one CSV per member type and four figures in `09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/<time>`.

`use` is demand over strength. `reason` names each rule that the largest listed bars cannot meet.

## Limits

- `approved` is always false. This is a calculated design and not a project drawing.
- Floors are rigid diaphragms in this analysis, so beams carry no axial force. The pull of an outrigger brace on the beam and joint is not in the beam design.
- Slabs, foundations, anchorage lengths and brace connections are not designed.
- Wall piers shorter than four times their thickness fall outside Annex A §5.1(3). `length_over_thickness` shows them.

The public command links here for the selection procedure. Compare any failed capacity checks alongside the [linear placement results](../model/linear_layout_matrix.py.md).


## Linear core trials

The [core section screen](../model/core_review.py.md) records the shear case and face independently of bending, axial tension and the IS 16700 §8.5.8 limit. The separate moment-equivalent shear remains a reinforcement-sizing demand. Gross-depth coupling stress is a lower bound. A clean numerical screen leaves actual joint design open.

NBC 105:2025 Annex A decides. `reason` and `use` hold only Annex A results: length over thickness (§5.1(3)), wall shear up to 0.62√fck (§5.2(3)–(4)), bending, end zones, joints and the diagonal steel of coupling beams (§5.5.2). `reference_flags` lists an exceeded IS 16700 §8.5.8 limit, or a coupling beam stress above the wall limit. Both are comparisons and fail no member.

## Column hoop selection and results

Filter longitudinal cages through the hoop and shear checks before vertical continuity, strength and joint checks. NBC 105:2025 Annex A §4.2.3(d), printed p.65, distinguishes leg centres from the outer link dimension under §4.3(c), pp.68–69. In the 1250 mm square example with 40 mm cover, five positions and a 12 mm link give (1170 − 12)/4 + 12 = 301.5 mm. Six positions give 243.6 mm. Verify arrangement, tie alignment, hooks, cover and clear spacing on drawings. If no cage works the failed reason remains visible and the CSV reports unavailable utilization. Write the design JSON after all tables and figures succeed.

## ULS and SLS together

NBC 105:2025 §5.3.2.2, printed p. 31, gives no ductility reduction at SLS, and the SLS model is stiffer. SLS forces therefore govern part of the beams and coupling beams. The design takes both limit states when both are saved. Without the SLS combinations it covers ULS only, prints a note and lists `ULS` alone in `limit_states`. The [load combination check](combination_checks.py.md) shows each combination by itself.

## Horizontal wall bars for the earthquake shear, 24 December 2026

`WALL_SHEAR_FACTOR` is 3. The horizontal bars of a pier are sized for three times the analysis shear, up to the NBC stress limit of Annex A §5.2(3), printed p. 77. The NBC checks of the section keep the analysis shear, so no use ratio changes. `horizontal_steel_shear_kN` holds the shear used for the bars.

The ULS forces are divided by the ductility factor, but a wall that stays strong in bending takes more shear in the earthquake. In the M6 trial above, the pier shear in the Kobe run was 1.8 times the design shear in the middle of all piers, 2.65 times at the 95th percentile and 3.3 times at most, and 121 of 225 piers needed more horizontal steel. NBC 105:2025 gives no such factor. The value 3 is the upper limit of `Ve = Ωv ωv Vu` in ACI 318-19 Eq. 18.10.3.1, used as a side reference. It only adds steel. `--wall-shear-factor 1` gives the NBC minimum.
