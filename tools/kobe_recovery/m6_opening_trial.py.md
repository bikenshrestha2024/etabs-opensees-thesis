# Static load transfer at the Story 1 W22 opening

[m6_opening_trial.py](m6_opening_trial.py) checks the connection between wall objects 405 and 476 and the replacement of header 474. Run it as a separate process. It wipes only its own OpenSees domain. It reads the staged M6 XY_02 and YX files and writes `Load_Path/Opening_474.json` and `Load_Path/Opening_474.csv` under the pair directory.

## Reproduce the trial

Use the project Python environment with OpenSeesPy. From the repository root set `M6_OPENING_ROOT` to the private `M6_Edge_Kobe` folder. In PowerShell run

```powershell
python -B tools/kobe_recovery/m6_opening_trial.py $env:M6_OPENING_ROOT
python -B -m pytest -p no:cacheprovider -q tests/test_m6_opening_trial.py
```

The JSON preserves input and implementation digests, the native version, original and trial tag mappings, model dimensions, host weights and signed six-component resultants. The CSV gives one row per independent load case. Preserve these files separately when comparing revisions.

## Scope and conventions

The trial calls the [project lintel planner and constructor](../../components/model/lintel_beam_hinge.py) with the staged TBI demand, retains the same nonlinear shear backbone across variants and uses the [project slab constructor](../../components/model/assembly.py) for the eight adjacent ShellDKGQ panels. The patch covers X from 14 to 16 m and Y from 5 to 7 m at Z = 3.8 m. All quantities use kN, m and kN m except displacement columns explicitly in mm. Positive Z is upward.

The two cuts clamp three jamb nodes each. For point loading, node 9186 receives ±100 kN vertically. For guided loading, all three right nodes move together by ±0.1, ±1 or ±5 mm vertically, with no point load. All other jamb freedoms remain fixed. The two ends of a rigid diaphragm are stationary in plane, so its other slab nodes have zero UX, UY and RZ when that restraint is active. Each sign starts from an unloaded domain. These are monotonic checks, without cyclic reversal history. Each uses 20 LoadControl increments, Newton, Transformation constraints, RCM numbering, BandGeneral and NormDispIncr at 1e-12 with at most 30 iterations.

| Variant | Added interpolation stations | Slab panels | Interior in-plane restraint |
| --- | ---: | ---: | --- |
| bare | 0 | 0 | None |
| shared | 0 | 8 | Fixed |
| flexible | 4 | 8 | Free |
| links_only | 4 | 0 | Fixed |
| distributed | 4 | 8 | Fixed |

All variants retain the four end arms, the upper midpoint arm to node 9186 on the left side of the spring and the lower midpoint arm to node 16870 on the right side. The four extra stations interpolate translations at 20%, 40%, 60% and 80% of the span. In `links_only` the host triangles remain without floor elements. The zero-weight third vertices are restrained and their reactions are checked against zero. This isolates transfer through interpolation and the stiff arms.

## Equilibrium and interpretation

The trial sums actions and reactions about the hinge at (15, 6, 3.05) m using the free moment plus the cross product of the lever arm with force. It checks each force and moment component and the free degrees of freedom separately, with an absolute tolerance of 1e-5 in the corresponding units. It also checks each host's translational force against its interpolation weight and verifies sign reversal.

The right-side free body gives the following independent equilibrium check. All terms come directly from native element forces or nodal reactions.

```text
right_Fz = hinge + right_slab_end + right_host - right_link_upper
```

At a +5 mm guided stroke with the distributed connection, the right reaction was 14,329.75 kN and the spring carried 2,569.74 kN. Removing the slab elements while retaining the interpolation and in-plane constraints left 14,295.59 kN. Keeping the slab and removing the four stations gave 2,646.40 kN. The extra constraints can transmit substantial force after spring yielding. These are imposed local strokes at clamped jambs. No wall flexibility, perpendicular edge beam, adjacent storeys, preload, earthquake inertia or damping is present. The trial cannot establish actual building forces, design capacity, the cause of a nonlinear convergence problem or ETABS equivalence.

## Two-half option

The inventory constructs all 100 native replacements separately from the building solution. It checks the distributed tag sequence against the staged element map. Removing the four added stations per opening leaves two Timoshenko halves, six arms and one shear hinge per opening. The trial checks original source nodes against mass, gravity, unfactored loads and load provenance and verifies both endpoints of every arm and beam. It compares generated coordinates, native element types and connectivity for an omitted `top_edge` key and an explicit empty list. It repeats all 16 signed two-half cases and requires identical results.

The low-level constructor accepts an empty list. The higher-level planner requires the optional `lintel_top_edge_fractions` argument to be omitted or set to `None` to disable interpolation. An empty fractions list is invalid there. A separate whole-building comparison would need a distinct model identity, fresh modal demand and damper sizing, updated inventory checks and recorder tags derived from the new element map. The current study uses a fixed demand to isolate connection effects. It does not update the production assembly or active histories.
