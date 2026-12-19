# XY roof corner at nodes 2434 and 4080

Run [m6_corner_trial.py](m6_corner_trial.py) from the repository in the prepared Python 3.12 environment with `KOBE_REVIEW_WORKER=1` and `KOBE_WORKER_REPO` set to the repository path. The first argument points to the existing One_Metre directory with its private `edge_history.py`, `m6_pier.py` and [m6_pier_dynamic.py](m6_pier_dynamic.py). Use one process per invocation.

```text
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> fixed
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> fixed --repeat
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> free
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> devices
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> reverse
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> free --trace
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> free --trace --repeat
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> slab --trace
python -B tools/kobe_recovery/m6_corner_trial.py <One_Metre> slab --trace --repeat
```

Output goes to `M6_Edge_Kobe/Load_Path/Corner`. Existing receipts are protected. The process uses one CPU with below-normal priority and checks available RAM and peak working set. Run the [load and device tests](../../tests/test_m6_corner_trial.py) using `python -B -m unittest discover -s tests -p test_m6_corner_trial.py -v`.

## What the tests compare

The four panels at 4080 are 106138 and 106139 from wall 16, plus 119723 and 119724 from wall 557. They share one node. The first edge extends 0.766667 m vertically from node 2434 at the floor 24 diaphragm. Floor shells 219, 220 and 263, beams 503 and 511 and diagonals 1320 and 1330 also meet at 2434.

The XY_02 rejection scans list the 12 largest corrections at each failed attempt, mixing translations and rotations. The 4080 Y and 2434 Z pair is absent from the first 13 lists and present in all nine starting at 2.80 s. The final four algorithms rank those channels first and second. These are last-iteration corrections. No accepted floor motion is available for the following rejected interval.

The six leading channels in those four attempts share the same order. They are 4080 UY, 2434 UZ, 12028 RX, 4081 RX, 4080 RZ and 12029 RY. The signed translation ratio ΔUZ(2434) / ΔUY(4080) spans 0.959311 to 0.959524, including the line search sign reversal. Both 12028 and 12029 belong to slab element 113384 in area 220. This repeated pattern locates the affected connection. It does not identify a particular material failure.

Each trial uses the original M6 geometry, assignments and unmodified shell materials. The roof U has 50 ShellMITC4s, including 40 checked confined sections. The two-storey U adds the matching 50 panels below. Wall mass uses self-weight contributions only. The roof carries the estimated storey 25 wall share. In the two-storey model the floor 24 vertical load is the difference between the estimated storey 24 and storey 25 shares at matching plan locations.

All 299 accepted drift and twist samples are retained through 2.8015625 s. The motion is relative to the fixed lower cut. Three prescribed in-plane DOFs per upper-floor wall node are checked at every committed step. Newmark integration, initial-stiffness Rayleigh damping, the displacement increment test and retry limits follow the [earlier wall trial](m6_pier_dynamic.py.md). Optional `--split 2` halves each recorded interval by linear interpolation. The clock begins after the five-step gravity ramp.

- `fixed` clamps floor 24.
- `free` clamps floor 23. Joint 2434 is free in Z and rotations about X and Y.
- `devices` adds the vertical projections of all eight native FVD histories on the two-storey U. A positive basic force pulls the i end toward the j end. The two links at 2434 are 104963 and 104973. Their projected sum is −216.887 kN at the final recorded time.
- `reverse` flips the assumed vertical forces because the raw recorder marks the sign as unverified.
- `slab` adds twelve floor 24 panels from areas 219, 220 and 263 to the `free` model. It includes the original element 113384 and uses the [native assembly function](../../components/model/assembly.py) with 150 mm ShellDKGQ slabs and a bending factor of 0.25. Each quadrant extends two metres from the corner. Slab cuts have free out-of-plane boundaries. The floor shares the prescribed 24th-floor in-plane path. Each square metre adds 0.810285 t divided among its corners, checked at two interior floor stations. Axial preload is unchanged because the building cut estimate already includes gravity.

The imposed loads omit the devices' feedback. Diaphragm constraints absorb horizontal end forces. Frame restraint, the remaining floor, common floor acceleration and independently prescribed boundary velocities are absent. The slab comparison introduces both plate stiffness and tributary inertia.

## Reading the receipts

The CSV records the maximum absolute discrepancy in prescribed displacement or rotation, largest absolute dynamic free forces and moments, corner channel residuals, two translations, the vertical edge deformation divided by height and its rank by magnitude among eleven bottom-row edges. The edge value includes preload and is a nodal estimate. The two wall force columns sum element resisting forces in global Y at 4080 for each wall. They omit damping and inertia. Each step checks the largest free reaction against the largest solver right-hand-side entry.

The JSON stores rejection details, the last row and each signed value at its absolute peak. A `--trace` run also queries the elements at the largest free force whenever the force exceeds 1000 kN or time reaches 2.79 s. This threshold only selects extra recordings. The slab runs also trace 2.59 s. The first fixed-cut receipt was completed from its full CSV after a row-rank serialization error. Its peak memory figure is unavailable.

## Repeated findings

At 2.59 s each repeated setup yielded the same row for every run of that setup. Signed residuals below are in kN. The free-joint and slab rows apply the same estimated axial loading and no device tractions.

| Model | Runs | 4080 Y | 2434 Z | Largest free force magnitude | Absolute edge strain rank |
| --- | ---: | ---: | ---: | ---: | ---: |
| Roof, 2434 fixed | 2 | <1e−9 in magnitude | Restrained | 0.0017 | 10 of 11 |
| Two storeys, 2434 free vertically | 3 | +81.847 | −3.906 | 89.002 | 11 of 11 |
| Two storeys with slab patch | 2 | +81.796 | −3.895 | 88.897 | 11 of 11 |

Freeing joint 2434 also introduces the lower wall, its mass, motion and axial share. The control cannot separate these effects. Adding the slab changed the 4080 residual by only 0.062%. At that same instant the slab control's largest residual was −88.897 kN at 4074 Z, despite an accepted displacement increment norm of 5.25e−10. Nodes 4074 and 4080 share wall element 106138. The low strain rank gives no evidence of a peak in vertical edge strain there.

The two slab CSVs are byte-identical. Both committed 304 steps and rejected 19 trials. Joint 2434 Z had the largest free force in eight of nine accepted states from 2.79 s. At 2.8015625 s, it carried a residual of −21.236 kN with a displacement increment norm of 1.18e−11. Node 4080 Y had a residual of −0.0493 kN. The local rejected-step 4080 Y correction never exceeded 2.31% of the largest absolute solver correction entry, a mixed translation and rotation comparison. These replays reproduce a nearby imbalance but cannot reproduce the building's final rejected trial because the imposed history ends at the previous commit.

## Reproducibility limits and follow-up

The fixed-cut runs first diverge at 2.7925 s. The three free-joint runs agree through 2.67 s, then first differ at 2.68 s, before any extra element query. They all reach the accepted XY endpoint with different rejection counts and terminal residuals. An extreme numerical outlier in the initial run did not recur. Exclude those endpoint magnitudes and single-run FVD sign sensitivities from quantitative conclusions. Maximum absolute boundary prescription error across all nine trials was below 3.7e−18 m or rad.

For a subsequent instrumented building run, retain the free RHS and last correction at 4080 Y, 2434 Z and 4074 Z, with the four wall panels around 4080 and the adjacent slab 113384. Inspect the 2.59 s event and every step after 2.79 s before accepting equilibrium. The tests give no basis for changing a material, loosening a convergence tolerance or inserting a joint restraint.
