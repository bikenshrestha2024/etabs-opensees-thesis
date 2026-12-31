# The one current building

[Source](../../../../components/model/common_sections.py) · [Test](../../tests/test_common_sections.py.md)

One list holds the sections that every layout M0 to M6 uses at every storey, and `CURRENT_STUDY` names the one study that new work uses. The current study is Trial 3, `OutriggerBeamsT3`, in the directory `OutriggerBeams/T3/Cases`. Codex, Claude, the GUI, both Studios and the headless tools read this file.

```powershell
python -m components.model.common_sections "<folder with M0 to M6>"
```

The command prints one line for each layout. It ends with exit code 1 when a layout differs.

| Member | Section since 31 December 2026 |
|---|---|
| Columns | 1300 × 1300 mm |
| 342 beams: storeys 1 to 11 and the ordinary ones of 12 and 25 | 650 × 1050 mm |
| 330 beams: storeys 14 to 24 | 650 × 950 mm |
| 78 beams at the brace and damper floors: 20 in storey 12, 30 in 13, 28 in 25 | 950 × 1150 mm |
| Steel braces of M1, M3, M4, M5 and M6 | round tube 406.4 × 20 mm, inverted V, no ribs |
| Core walls and coupling beams | 600 mm |
| Steel plate in the middle of every wall pier | 55 mm in storeys 1 to 5 and 36 mm in storeys 6 to 25, fy 345 MPa. None in the coupling beams |
| Slab | 140 mm |
| Concrete | M45: [cube strength 45 MPa, cylinder strength 36 MPa](../sections/concrete_grade.py.md#cube-or-cylinder) |
| Dampers of M2, M4 and M6 | Cd 5,200 kN(s/m)^0.4, α 0.4, K 362,478 kN/m for each leg |

`ROUND_MM` is the only place in the code that holds the size of the brace. The [sizes page](../../../validation/20261230_FINAL_SIZES/README.md) has the reasons and the checks.

`beam_schedule(storey)` gives the beams of one storey and `plate_schedule()` the plate of every storey. The check compares each beam and plate with its own storey, so a right size at a wrong place is refused too.

## Older buildings are refused

| Step | What it does with another building |
|---|---|
| Nonlinear run | `require_current` stops it before anything is written |
| Damper sizing of the building | `require_current_study` stops it |
| Gravity, ESM and MRSM of M0 to M6 from the shared study | `require_current_study` stops it |
| Opening a saved study | Works. The first difference stands beside its name |

Until 27 December 2026 these steps only printed a warning. The study that the GUI remembered and several shortcuts still pointed to the ribbed brace without wall plates, so two people could check two buildings and get two strengths for one member.

`FORMER_BRACE` holds the ribbed 350 × 350 × 16 mm tube with 84 × 15 mm ribs. Only code that reads that archive uses it, through `former=True`. The models of M2, M4 and M6 still list a brace section at the places of the dampers. The builders leave these members out, so the check does not count them.

## Change a size

1. Change it here, and give the new study its name in `CURRENT_STUDY`.
2. Measure every number again that belongs to the member. `test_brace_pull.py` fails for another tube until its [share of force after buckling](../nbc105/reinforcement_design.py.md#beams-above-the-braces) is measured.
3. Run gravity, ESM, MRSM and the common bars of all seven layouts, then the earthquake trials.

### Archived U800 design inputs

Use the [load ledger](../../../validation/20261227_U800_ROOF/Build/Components.csv) with the model hashes. The seven models have Fe550 longitudinal design checks. The assigned roof carries 720 kN unfactored live load at 95 m. Each lower level carries 1,920 kN. A section match alone does not qualify the detailing or the nonlinear steel law. The archive remains readable.

## Level800 connection mass

The archived hardware study is Level800/U800. The [active checks](../../../validation/20261227_WIDTH_REVIEW/README.md) supersede the earlier load ledger for this run. A mixed campaign with different stud distributions or missing receiver weights is rejected. A historical study can still be inspected on its own. Match the seven model hashes before interpreting results.

The receiver side box is 2.910 m above the lower level. The crosshead is 2.455 m above it. An upper reference offset of 1.345 m cannot be used as either elevation. The 750 mm comparison uses the same receiver masses and has a separate study folder.

## Beam 800 × 1,050 mm with 4.00 m storeys

The 4 m study pairs a 1.050 m beam with side-box and crosshead centre elevations 3.110 m and 2.605 m. Keep the recovered 3.8 m data with its own dimensions. See the [evidence and limitations](../../../validation/20261227_BEAM800X1050_STOREY4000/README.md).

### Member4000 study

The explicit Member4000 marker selects the 25 × 4 m member study with 800 × 1,050 mm beams, Fe550 and zero separate connection weights. Check it as a complete set. The Level800 source files remain distinct. Verified damper hosts are replacement positions with a mass reserve. They provide no second brace in the active model.

## Current schedule

The check compares all 750 widths, depths, inertias and assignments, the wall plates, 25 elevations and the replaced legs. A width over the depth of the section is refused. Storeys 13 and 25 are 3.80 m and all others 4.00 m high.

`Depth650_4000` was the current study from 27 to 30 December 2026. It had 36 mm plates in all storeys and no beams of 950 mm depth ([schedule](../../../validation/20261227_DEPTH650_4000/README.md)). It stays readable like the flat 4 m schedules, and new runs on it are refused.

The shared runner refuses Trial 3 as well and names [Review 57](../../../validation/20261230_REVIEW57/README.md). Its steps install the bars of the trial tables.
