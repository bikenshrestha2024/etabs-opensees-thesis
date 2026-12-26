# Beam hoop review • 20261226_230921

The latest checked M0–M6 study at this review uses M45, 550 × 1000 mm beams, CHS 406.4 × 20 mm and a centred 36 mm plate. These are trial sizes. Fixed openings remain. The 480 mm beam and P28 option has its own record. The archived files remain unchanged. No production analysis was started for this review.

The common schedule for all seven layouts supersedes 230155. The check reads 343 saved first-order combinations, 49 per layout. Wall mass already deducts displaced concrete once. The checked elastic model uses 282 mm concrete on each side of the plate within 600 mm. Preserve this basis in nonlinear fibres and any new weight calculation. The 225 new pier elastic-history ratios peak at 0.636141. Elastic results cannot establish nonlinear acceptance.

### Check both tension faces before selecting hoops

The revised archive changes 124 hoop arrangements. All 1,786 recorded beam stresses reproduce with a factor of 1.02 on shear alone. The archived selector picked the face with less longitudinal steel. The two-layer top face can have a smaller effective depth and require more hoops. The independent two-face check identifies eight common midspan zones. They recur in each layout.

| Level | Beam IDs | Saved | Trial | Peak area ratio, saved → trial |
|---|---|---|---|---|
| 12 | 380, 388, 396, 404 | 6 legs Ø16 @ 300 | 6 legs Ø16 @ 250 | 1.008752 → 0.840627 |
| 24 | 508–511 | 6 legs Ø12 @ 200 | 6 legs Ø12 @ 150 | 1.007473 → 0.755604 |

Dimensions in mm. These trials keep diameters and leg counts unchanged. The pitch check covers equivalent stress, total area, outer legs and spacing with the archived geometry assumptions. The revised selector in the repository checks both faces and may choose other leg counts under its minimum-area rule. Do not combine the two schedules. Check actual cover, tie centrelines, support of longitudinal bars, bend radii, development, congestion and torsion detailing before adoption. Regenerate and compare the actual nonlinear sections and bar hashes after choosing one schedule. The current exported runtime copies are distinct from the updated selector.

### Beam end margin

With zero axial force the combined check on a given face is the maximum over signed moment plus equivalent torsion, divided by that face's fixed resistance. Let b be the saved unscaled face ratio, U the maximum signed moment divided by resistance and W the maximum equivalent torsion moment divided by resistance. For a factor s ≥ 1 on moment only, a lower bound is max(0, sU, b+(s−1)(b−W)) and an upper bound is max(0, b+(s−1)U). The lower bound uses the original governing case and the peak moment case. The upper bound adds the largest possible moment increment to the original envelope. Take the larger result across both faces.

All 1,500 end-zone bending ratios are consistent with s = 1.005. Beam 802 in M4 reaches 0.999872. At s = 1.01 relative to the original moments, 208 to 224 end zones would exceed unity, with torsion fixed. This hypothetical comparison does not predict actual mesh changes. Neither factor is a code requirement or proof of convergence.

### Remaining checks

1. Match the archived actions to the actual design generator. M0–M3 and M4–M6 have different bundled beam-selection scripts. Reconcile signed forces at common physical cuts with locally refined floor meshes. The older mesh checks are historical controls.
2. Confirm slab, beam and column volume conventions and FVD host masses. Trace slab weight, finish, partitions and live load separately. M2 and M4 still lack matching successful load-path job receipts despite newer passing balances. Preserve both records.
3. The 30% residual brace sensitivity separately flags 56 apex moments, 168 shear stresses and 176 hoop areas with the saved cages. Confirm the brace response and governing rules before choosing an envelope. Keep the separate IS screen of 10 pier and 72 coupling flags, Annex B comparisons and the fixed-opening pier geometry exceptions visible.
4. Verify second-order response, changed member demands, composite action and connectors, confinement, anchorage and device force, stroke and velocity on the selected common model. Verify the recorder map and energy balance before any full histories. Approval remains false on all seven layouts.

[Two-face exceptions](Hoop_review.csv) · [Archived checks and source hashes](Screen_230921.json) · [Physical load paths and literature](../FLOOR_TRANSFER.md) · [Audit method](../../source/components/nbc105/net550_screen.py.md)
