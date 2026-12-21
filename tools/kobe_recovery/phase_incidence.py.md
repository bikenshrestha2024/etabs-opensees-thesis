# Which nodes did the direct M6 pilot inspect?

[Reader](phase_incidence.py) · [Tests](../../tests/test_phase_incidence.py) · [Preload inventories](nodal_phases.py.md) · [Native recorder](assembly_scan.py.md) · [Matrix checks](phase_tangent.py.md)

Call `audit(root, folder)` with two Python paths. Supply the private `NodePhases` directory as `root` and the specific inverted V pilot's `Cube/XY` or `Cube/YX` as `folder`. The function reads the model, element map, schedule, trial and phase receipts and the four node CSVs. It never opens an OpenSees domain or changes a file. A missing or inconsistent input raises `ValueError`.

The three preload phases and the direct recorder use two meanings of `opening_ids`. A point on an upper beam can also form the sill of the opening above. Counting that node twice as a coupling connection would assign forces to the wrong beam.

| Evidence | How membership is checked |
| --- | --- |
| 1. Openings | The 1,408 distinct nodes include jambs, sills and headers. In the recorded study 288 nodes belong to two perimeters. The member tags come from the staged area map, with two halves, one spring and six arms per header. Each tag has two endpoints. Ten distinct nodes belong to each of 100 headers. |
| 2. Walls | Each of the 4,250 wall panels has four distinct corners. The scan must list exactly the incident panels of every one of the 4,662 wall nodes. This includes the 408 perimeter nodes outside the header sets. |
| 3. Building | Both earlier inventories must equal the corresponding incidences extracted from all 20,755 nodes. The direct scan must match the union of the wall and header nodes. Their 600 common nodes yield 5,062 distinct scan rows. A matching row count alone cannot detect a swapped node or panel. |

The result contains the orientation, SHA256 of `Scan_Nodes.csv` and dimensionless counts. The counts apply to this mesh and common inverted V schedule. The underlying tag assignments derive from the stored [coupling topology](coupling_scan.py.md) and four-corner [wall inventory](wall_scan.py.md).

This tests recorded connectivity. A header station has displacement and end-action checks. A wall node identifies the incident panels where layer stress and strain are sampled. The other building nodes are part of the preload inventory. This CSV cannot establish stress repeatability at those other nodes at high drift. Review committed times, the actual scan histories, equilibrium, material evidence and stiffness separately.

## Vertical ties between the spring and the floor

`ties(root)` reads the same study's frozen seismic preload. The capture receipt binds the native end actions and the staged area map identifies the fifth of six arms in each [header](../../components/model/lintel_beam_hinge.py). This arm goes from the first shear spring node i to its floor seat j. The reader checks the coincident spring nodes, arm direction, slab attachment, diaphragm DOFs and master elevation. It assumes no particular release. A different connection requires fresh evidence.

For an unloaded linear arm, transport the j-end actions to i using the undeformed span **r** = **x**ⱼ − **x**ᵢ. The [resultant calculation](m6_joint_equilibrium.py) evaluates **F**ᵢ + **F**ⱼ and **M**ᵢ + **M**ⱼ + **r** × **F**ⱼ. The reader reports the largest absolute component of each error separately in kN and kN·m. It also returns the signed global i-end Fx and My. In the saved preload, arms at openings 462 and 710 each transmit about −124.39 kN in X and −93.31 kN·m about Y through a 0.75 m vertical offset. All 100 arms balance within 1.5 × 10⁻¹⁴ kN·m in moment and zero recorded force error. Equal and opposite actions can still restrain the coupling beam. This calculation cannot establish whether the connection represents the physical detail or whether the full nonlinear building solution is accurate.

For a local replay, set `M6_PHASE_CUBE` to the absolute bounded verification folder ending in `Cube`. From the checkout run `python -B -m pytest -q tests/test_phase_incidence.py`. Without that variable the three private checks skip. No model files are included in the tests.
