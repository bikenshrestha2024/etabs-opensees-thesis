# Elastic time history of every member

[Source](../../../../components/linear_time_history/member_check.py) · [Test](../../tests/test_elastic_member_check.py.md) · [Load combinations](../nbc105/linear_foundation_combinations.py.md) · [Combination check](../nbc105/combination_checks.py.md) · [Common bars](../nbc105/common_design.py.md)

Checks every beam, column, wall pier, coupling beam and steel brace under all linked earthquake pairs on the elastic building, with X and Y acting together.

```powershell
python -m components.linear_time_history.member_check "<layout>" [more layouts]
```

The form has the button **Elastic member check**, and **Run all checks** has the stage *Every member under the linked records, elastic*.

## Method

| Step | Rule | Where in NBC 105:2025 |
|---|---|---|
| Model with 32 supports, cracked ULS stiffness, seismic mass | same model as the response spectrum | §8.1.1.1–2, p. 42 |
| P-Delta | the storey weight on the swayed floors changes the modes, `with_pdelta` | §8.1.1.3, p. 42 |
| Damping | 5% in every mode | §8.1.1.5, p. 42 |
| Records | the eight matched pairs, at their matched level | §§8.1.2, 9.3.2.2(a), pp. 42, 46 |
| Force of a member | gravity + elastic earthquake force / Rμ, with Rμ 3.5 | §8.1.3.2, p. 43 |
| Combinations | DL + 0.3 LL and 0.9 DL with the earthquake | §3.6.1, pp. 19–20 |
| Result of a member | mean of the records when there are more than 7, else the largest | §8.1.3, pp. 42–43 |
| Storey drift | elastic, limit 0.025 | §§5.5.3, 8.1.3.1, pp. 37, 43 |

Page numbers are printed page numbers. The forces of 48 modes are added at every time step (mode superposition) and the mass outside these modes follows the ground. A test compares this with a direct OpenSees time history.

All forces of a member belong to one instant. `instants` looks in 20 directions of the six force components for the governing instants, first every 0.02 s and then at every sample around the peak. The strength rules are those of the [combination check](../nbc105/combination_checks.py.md).

## Files

`06_LINEAR_TIME_HISTORY/MEMBER_CHECK/<time>` holds:

| File | Content |
|---|---|
| `Elastic_Member_Check.csv`, `.json` | result of each member group, periods, base shear, drift |
| `Elastic_Member_Use.csv` | use of every member in every record |
| `Elastic_Member_Peaks.csv` | peak P, V, T and M at both ends of every member in every record, before the division by Rμ |
| `Elastic_Storey_Drift.csv` | storey drift in every record |
| `Elastic_Modes.npz` | member forces of every mode, about 4 MB |

`member_history` gives the full force history of any member from `Elastic_Modes.npz` and a record, without a new solver run. The next check of the same model reuses this file. It also names how the coupling beams were modelled (`coupling_beam_basis`). Modes saved while they were shells are left aside and solved again, because the model file does not show the difference.

## Use in the bar design

A response spectrum check looks at X and Y one after the other. In a record both act at once, so a corner pier can get more uplift. `pier_history` gives the wall design the use of a pier under the records, and the design adds vertical bars until the use is at most 1.

## Limits

- Dampers are not in the elastic model, because their force depends on speed. M2, M4 and M6 are on the safe side here.
- The raised force beside a brace (Annex B §6.2) belongs to the spectrum design and is not repeated here.
- The records run in one orientation, X with the first and Y with the second component.
- A pass is a number inside its limit, not a design approval.

## Saved modes of a plated wall

Saved modes are used again only when they say `wall_concrete: BESIDE_PLATE`. Older ones hold the full 600 mm of concrete beside the plate.
