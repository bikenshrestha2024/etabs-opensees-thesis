# M0 frame reinforcement from M0 actions

The comparison covers 25 floors, 750 spans (3,300 segments), 1,750 beam zones, 450 column segments and 900 joint directions in each schedule. The only layout used for design is M0. No brace pull, adjacency factor above 1 or FVD enters the calculation. Each width has its own gravity, stability and earthquake forces from the locked complete building assembly. The concrete section sizes are 750 or 800 × 1,000 mm beams and 1,300 mm square columns. The schedules use M45 and Fe550, with shear reinforcement strength limited to 415 MPa in the section checks.

| Schedule | Beam width (mm) | Beam use | Column use | Peak beam shear stress (MPa) | Minimum nonroof column/beam strength | Joint shear use |
|---|---:|---:|---:|---:|---:|---:|
| Standard | 750 | 0.999900 | 0.967976 | 2.78462 | 1.64348 | 0.54995 |
| Standard | 800 | 0.999824 | 0.925366 | 2.62945 | 1.57194 | 0.51498 |
| Reserve95 | 750 | 0.949950 | 0.890812 | 2.97813 | 1.64348 | 0.54995 |
| Reserve95 | 800 | 0.949992 | 0.925366 | 2.81151 | 1.47624 | 0.51498 |

**Reserve95 is a sensitivity.** The 0.95 ceiling is an analyst-selected target for longitudinal flexure, beam link area demand (including outer legs) and column interaction. The ordinary rules still govern hoop spacing and joint checks. The analysis forces and material strengths stay unchanged. Stronger end reinforcement increases capacity shear, which accounts for the higher peak stress at the end of beam 323 on floor 11. The retained 1.4 overstrength and 1.05 mesh factors still apply. The joint check considers 864 nonroof directions. The source method waives strong-column checks on 36 roof directions and retains joint shear checks there.

All four schedules use single-layer Ø36 or Ø40 beam faces. Column cage A is 20Ø36 and B is 28Ø36. Both Reserve95 schedules use eight B cages at storey 1 and 442 A cages. Only cages listed in Columns.csv apply. In M0 the ordinary 65 mm offset between crossing directions also applies at levels 12, 13 and 25. Both crossing tables meet the projected 25 mm target. This geometry screen omits hook bends, splice development, wall cages and embedded connectors.

**Anchorage remains open at 250 beam ends per option.** WallEnds.csv lists both faces at each end. The 282 mm face-to-plate depth excludes penetration of P36. The exterior-column hook length is a comparison only. It does not qualify an anchorage into a plated wall. No member redesign for slabs, walls, coupling beams or plate transfer is included here. The frame checks alone cannot authorize NLTHA or construction. Revising physical mass or stiffness, including any separately modelled reinforcement mass, requires fresh global actions. A shared M0–M6 schedule requires a separate design across layouts.

## Verify a published copy

Run `python -B verify_published.py` from this directory. The script uses the Python standard library and reads the 12 CSVs under each of Standard/U750, Standard/U800, Reserve95/U750 and Reserve95/U800. It verifies the pinned file digests for this comparison, including the recorded model, configuration, force-set and FRAME25 digests in Sources.csv. It also checks schedule counts, section dimensions, cross-table consistency, beam sway and shear, maxima and outstanding holds. It cannot independently authenticate absent solver files. Keep the CSVs byte-identical except for LF/CRLF normalization.

## Reproduce from the analysis archive

Use a separate working copy. Place these scripts in `outputs/WidthReview/BaseDesign` alongside `outputs/WidthReview/directions.py` one level above. Preserve the original `outputs/Level750` and `outputs/Level800` directories including Build, Frame and U750 or U800, the corresponding project repository and its analysis environment. From the repository root run the following commands, once per line.

```text
python -B ../outputs/WidthReview/BaseDesign/run.py 750 standard
python -B ../outputs/WidthReview/BaseDesign/run.py 800 standard
python -B ../outputs/WidthReview/BaseDesign/run.py 750 reserve
python -B ../outputs/WidthReview/BaseDesign/run.py 800 reserve
python -B ../outputs/WidthReview/BaseDesign/verify_published.py
```

The reader checks the identity of both width studies against the archived model registers. For each selected width it authenticates M0's 49 result folders, compresses them into 25 force groups and restores 16 saved frame-only 25% groups (eight first order and eight with P-Delta). Groups.csv distinguishes signed forces from spectrum envelopes. The two selector settings use the archived Frame scripts with an M0-only expected zone count and quarter file path. Each new schedule undergoes capacity shear, interaction, joint and projected routing checks. The full intermediate Demand.json and Recheck.json remain local. No new solver run is needed for this fixed-force comparison.
