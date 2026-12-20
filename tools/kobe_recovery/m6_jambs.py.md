# Opening edges and the moving residual in M6

The original YX building reached 2.90 s only after cutbacks at multiple wall locations. These tests replay every recorded floor motion increment, including the short recovery intervals. They use rigid in-plane motion at the upper cut, a fixed lower cut, the wall self-mass, an estimated axial force from the seismic load ledger and the corresponding building's Rayleigh coefficients. They exclude adjacent floor bending, uncut storeys, individual dampers and imposed ground acceleration. The original law is FSAM in the confined matrix. The comparison fits the compressive peaks of the core, web and cover concrete while retaining the steel.

Run `python m6_jambs.py 2.90` in the private One_Metre directory with the archived edge_history.py and the updated m6_pier and m6_pier_dynamic helpers next to the script. The independent `python m6_jambs.py 2.13 --shared-xy --nodes 14718` reads RevisionDriver/history.py and the separate shared-node history. Both write new CSV and JSON files under M6_Edge_Kobe/Load_Path/Jambs. Pair files by node and motion SHA. Split 2 halves every recorded interval, never crossing a motion knot. Do not reuse a filename.

| Node and location | Original cut on recorded steps | Original with half steps | Peak fit on both clocks |
|---|---|---|---|
| 14749, first-storey east corner | 2.90 s, no retries | 2.90 s, no retries | Both reached 2.90 s |
| 19364, first-storey central opening | 2.90 s, no retries | 2.90 s, 7 retries | Both reached 2.90 s |
| 19352, storey 3, wall 530 | 2.90 s, 26 retries | 2.90 s, 49 retries | Both reached 2.90 s |
| 19579, storey 15, wall 567 | 1.92 s, 64 rejections | 1.93 s, 64 rejections | Both reached 2.90 s |
| 14718, shared XY first-storey east corner | 2.13 s, no retries | 2.13 s, no retries | Both reached 2.13 s |

The storey 15 cut exhausted its retry budget earlier than the building. Do not use its partial peaks as full-window comparisons. At storey 3, maximum imbalance over all free translations in the original cut reached 77.43 and 77.76 kN. The maximum X imbalance at the monitored node was only 0.511 and 0.295 kN respectively. The fitted storey 3 runs had no rejections and less than 0.000005 kN peak free force. At 14718, the original-law XY local Z imbalance stayed below 0.000001 kN. This does not reproduce the building value of 2.01 kN at 2.12 s. Boundary actions and state history matter.

The central H cut contains 70 panels on five objects and 15 stations at each bounding floor. The east U cut has 50 panels on three objects and 11 stations per floor. Both have 40 confined sections. Subdivision alone did not remove the original discrepancy. Material sensitivity here cannot establish the exact cause of a rejected building iteration. See [the local same-strain comparison](m6_layer_replay.py.md).


## Shared XY at the base of wall 405

Use `python m6_jambs.py 2.34 --shared-xy --nodes 18663 18660 18937` with the same files. The central cut monitors two nodes from the same model. The matched steps gave peak local Z imbalances at 18663 of −0.344 and −0.361 kN. At 18660 the peaks were −0.774 and −0.763 kN. The cut omits the actual floor and header forces. Its small peaks do not explain the building observations. The [strain-driven study](m6_wall405_replay.py.md) reproduces the actual vertical imbalance using the building recorder.

The storey 4 east cut at 18937 reached 2.34 s with eight rejections at each resolution. Its largest free residual was 39.55 and 41.89 kN. The matched fit controls had zero retries. Their largest free forces were below 0.000001 kN.

## Alternative time integration

`python m6_jambs.py 2.90 --trbdf2 --nodes 19579 19352` applies [OpenSeesPy TRBDF2](https://openseespydoc.readthedocs.io/en/latest/src/trbdf2.html) to the same confined sections with the same displacement tolerance, Rayleigh terms and motion knots. Outputs remain separate in Load_Path/TRBDF2. At 19579 the trial stopped at 1.645 s after 53 retries and the half-step repeat stopped at 1.95 s after 64. Both stop short of 2.90 s. The alternate method is excluded from the live analyses.


## Check repeatability at the roof and along the second-storey jamb

The original YX building rejected steps involving node 19520 (east roof, wall 557) and 19133 (central roof, wall 508). At each node two wall panels meet. These roof nodes were free in X. Rejections near 3.29 s also involved a western node 18985 with four attached wall panels. A dominant correction is a numerical observation. It does not establish damage at these locations.

Run from the one-metre working folder with its existing Python environment and driver paths. Select the optional roof and shared-node monitors explicitly. This keeps earlier command defaults unchanged.

```powershell
python m6_jambs.py 3.18625 --nodes 19520 19133 --repeat 1
python m6_jambs.py 3.18625 --nodes 19520 19133 --repeat 1 --matrix
python m6_jambs.py 3.18625 --nodes 19520 19133 --repeat 2
python m6_jambs.py 3.18625 --nodes 19520 19133 --repeat 2 --matrix
python m6_jambs.py 3.29 --nodes 18985 --repeat 1
python m6_jambs.py 2.805 --shared-xy --nodes 215 4008 --repeat 1
```

The first batch recorded a free force of 6.90 × 10¹⁶⁴ kN in the original central half-step cut at 2.64 s. A new process with the same input motion gave 28.92 kN at that time. The impossible observation invalidates that batch result. The local harness now starts one process per combination and stops after preserving any gross free-force outlier above 100,000 kN. This guard detects corruption. It provides no acceptance tolerance. The two numbered folders protect earlier results. The second run checks each CSV digest, clocks, input identity, all recorded rows and total retry counts against the first. A repeated failure can have identical records.

| YX control | Original cut | Changed boundary concrete only |
| --- | --- | --- |
| 19520, recorded steps | 6 retries and 173.99 kN peak free residual | No retries and 3.43 × 10⁻⁶ kN |
| 19520, half steps | 36 and 22 retries in separate runs, about 197 kN | No retries and 0.00276 kN or less |
| 19133, recorded steps | Stopped at 2.8300 s after 64 retries | No retries and 3.43 × 10⁻⁷ kN or less |
| 19133, half steps | Stopped at 2.8325 s after 64 retries | No retries and 2.41 × 10⁻⁷ kN or less |

The east half-step histories diverged immediately after 2.055625 s. A web-only substitution retained the large residuals. For the west cut the original controls exhausted 64 retries at 2.13 and 2.7725 s. Both substitutions together reached 3.29 s without a retry at both resolutions. The comparison implicates the boundary concrete treatment in these **local** tests. The substitute changes cyclic work and requires independent material validation before any design use.

Shared XY cut 4008 at storey 15 gave 28 and 27 retries with the prescribed motion. At 215 the original central pier alone gave nine retries per resolution. The peak absolute Z residual at 215 was below 0.000001 kN, far below the 106.276 kN observed in the building at 2.805 s. See the [combined test of opening 473 and wall 403](m6_joint215.py.md).
