# Prior mesh · whole-height diaphragm checks

These figures are from the earlier first-order elastic study. The prior floor mesh had 7,000 slab panels and 3,800 wall panels. The current optimized M6 building has 14,800 slab panels and 4,250 wall panels. The results below do not qualify the current rigid floor or identify a cause of nonlinear step rejection.

## Reproduction

Run `python -B -m tools.kobe_recovery.tower_diaphragm_review STUDY_DIRECTORY` from the repository root. The private study directory contains the 28 original JSON solutions in `Diaphragm_Tower` and the 84 comparisons in `Tower_Diaphragm_Cases.csv`. The reader never writes to the original files. Matching solution metadata checks consistency within the saved pairs. It cannot verify the underlying geometry against an unavailable source model.

Each layout has two slab formulations. Each formulation has a rigid and a semi-rigid solve for X and Y loads with centred and ±5% transverse offsets. The reader compares 9,425 joints per load pair across 25 storeys. It checks joint identity, sign, nonzero reference displacement, total applied lateral load and recorded equilibrium errors before recomputing the [project diaphragm arithmetic](../../components/nbc105/clause_02_general_principles.py). The force and moment cutoffs of 0.001 kN and 0.01 kN·m are numerical filters from this study.

## Maximum excess over the rigid solution (%)

For every joint, the numerator is the magnitude of its semi-rigid displacement minus the magnitude of its rigid displacement in the loaded direction. The denominator is the magnitude of that same rigid displacement. Entries give the maximum percentage across joints and offsets. A point above 10% triggers the project's review flag.

| Layout | DKGQ X | DKGQ Y | MITC4 X | MITC4 Y |
|---|---:|---:|---:|---:|
| M0 | 19.594 | 4.728 | 20.164 | 4.772 |
| M1 | 19.769 | 4.910 | 20.347 | 4.857 |
| M2 | 19.594 | 4.728 | 20.164 | 4.772 |
| M3 | 19.929 | 4.992 | 20.518 | 4.937 |
| M4 | 19.817 | 5.000 | 20.399 | 4.956 |
| M5 | 20.004 | 5.009 | 20.596 | 4.953 |
| M6 | 19.897 | 5.032 | 20.481 | 4.980 |

The X direction exceeded the screen in every layout. The lateral test omitted gravity preload, P–Delta, nonlinear degradation and dynamic damper action. It removed the steel hosts assigned to dampers. This helps explain the near coincidence of M0 and M2. These percentages measure a displacement comparison under static loading. They do not measure modal participation.

A separate historical M6 gravity check applied 286,419.758 kN before the edge beam additions. The DKGQ rigid and semi-rigid solutions transferred 117,863.485 and 117,419.793 kN to the core respectively. The corresponding wall 405 forces of 7,177.711 and 7,169.676 kN are already included in those core totals. The [current full-building checks](m6_kept_runs.md) use a different assembly. Recheck the floor pair with matching mass, actual openings, revised beam attachments and common loads before drawing a current-model conclusion.
