# Native wall material comparison on three M6 cuts

**The fitted damage model is worth further testing. None of the alternatives qualified as a replacement for the tower.** Through the first 2.20 s of imposed XY motion the fitted model solved 1.73–1.81 times as fast as the current Direct hybrid. At larger imposed displacements, every variant failed to reach 3.30 s on areas 407 and 426. Some converged steps had appreciable force imbalance after commitment. A short runtime or a similar peak alone would give a misleading ranking.

## Reproduce

Use a fresh Python 3.12 process with OpenSeesPy 3.8.0 in the portable checkout. `M6_OPENING_ROOT` names the case directory and `KOBE_WORKER_REPO` the pinned worker checkout. Keep the private relative layout described by the [input audit](m6_wall_audit.py.md). No building model is launched. Each native test destroys its process-local domain with `wipe()`.

```powershell
$direct = Join-Path $env:M6_OPENING_ROOT "Load_Path/Step_Trials/Direct"
python -B -m tools.kobe_recovery.m6_wall_trial $direct --worker-repo $env:KOBE_WORKER_REPO --run-name Native
$env:M6_WALL_TRIAL_TEST = "1"
python -B -m pytest -q -p no:cacheprovider tests/test_m6_wall_trial.py tests/test_m6_wall_audit.py tests/test_m6_wall_law_trial.py tests/test_m6_wall_law_calibration.py
```

The CLI uses one worker and requests one BLAS, MKL and OpenMP thread before loading numerical libraries. The command creates `Window_245_345/WallTrial/Native` exclusively. For a rerun, choose another short alphanumeric run name. Native warnings are expected at the documented failures. `Report.json` records source and history hashes, input fingerprints, control paths, timings, incomplete tests and coupon results. `History.csv` includes each fully preloaded state and all subsequent committed stations of the long trials. Gravity failures have no history rows. Treat a folder without a final report as incomplete.

## Inputs and controlled comparisons

[The materials audit](m6_wall_audit.py) first checks both XY and YX archives and the pinned source. This test uses XY loading only. It decodes the original V118 coordinates, shell connectivity, element map and boundary records. Each cut has ten ShellMITC4 elements, five boundary panels, five web panels and 18 joints. Each is 2.0 m wide, 3.8 m tall and 0.6 m thick. The three locations come from the [Direct correction review](M6_FRAME_WALL_REVIEW.md).

| Source area | Storey | Included node | Wall Y, m | Axial proxy, kN |
|---|---:|---:|---:|---:|
| 407 | 24 | 18676 | 6 | 579.98 |
| 426 | 5 | 18787 | 6 | 6,140.34 |
| 556 | 2 | 19514 | 12 | 6,931.72 |

The [existing pier method](m6_pier.py) distributes gravity by line length. Here the force is 2/16 of the X wall total at each cut in the hashed SharedGravity M6 seismic storey table. The three top nodes carry 25%, 50% and 25% by tributary width. All base DOFs are fixed. The upper edge has common prescribed UX, fixed UY and RZ and free UZ, RX and RY. Eight equal increments apply gravity at zero UX.

The XY storey-centre history provides 427 stations through 3.30 s. The first 10,675 data rows including all 25 levels are checked with their header against the frozen SHA-256. At each station the top moves by `3.8 × drift_X − (wall_Y − master_Y) × interstorey_RZ_rad` in metres. Midpoint trials halve every imposed increment by linear interpolation. The source clock labels a quasistatic path. These motions include reversals and come from the original model even for the alternatives. Axial force and individual joint motions remain proxies. The test omits inertia, damping, out-of-plane imposed motions, headers, orthogonal piers, slabs, coupling to the rest of the storey and through-building axial redistribution. It cannot locate the cause of a tower rejection or predict the response of a modified tower.

### Section construction

The [native layered factory](../../components/nonlinear_time_history/core_wall_history.py) builds the web and reinforcement. Every variant uses seven symmetric layers, two external PlateRebar directions per face, and the archived effective confined depth for each boundary panel. Both embedded reinforcement ratios are zero wherever FSAM is used. The section check sums all thicknesses and checks each steel direction separately. Changing the bar ratios also changes concrete cover depth to keep 600 mm overall. The ratio change represents a different mechanical assumption.

| Variant | Web and outer concrete | Boundary middle layer | External SteelMPF |
|---|---|---|---|
| `direct` | Original PEER plastic damage inputs | Archived confined ConcreteCM in FSAM | 402.72 MPa, 0.740% each way |
| `matched` | V161 peak-fitted plastic damage | Same confined ConcreteCM in FSAM | 415 MPa, 0.838% horizontal and 0.524% vertical |
| `fitted` | Same as matched | Plastic damage fitted to each cage peak and strain | Same as matched |
| `split` | Same as matched except unconfined ConcreteCM in FSAM at the middle of web panels | Same as matched | Same as matched |
| `fsam` | V161 unconfined ConcreteCM in FSAM throughout | Same as matched | Same as matched |

Compare **fitted against matched** to isolate changing the confined matrix law. Compare matched against Direct to measure the combined effect of updating the web, outer concrete and bars. The cage peak inputs remain separate from V161. No fit validates confinement detailing, unloading, dowel action, biaxial failure, energy regularization or ultimate strain. The original receipts do not include every runtime material argument. The reference follows the audited builder and panel register.

For another isolated cut, call `data = load_inputs(direct, worker_repo)` with paths. Filter `data["panels"]` to the selected integer element tags. In a fresh domain call `web, boundary = sections(api, props, data["peer"], data["assignment"], variant, selected_panels)` once. Assign `boundary.get(element_tag, web)` to each ShellMITC4. Reserve tags 330000000 through 330099999 in material and section namespaces. The compact tags in this helper differ from the source section IDs.

### Compression checks

The direct plastic damage input of 55.779 MPa is a **threshold**. In the [free-lateral compression coupon](m6_wall_law_trial.py.md), the original web matrix reached 99.278 MPa at a compressive strain magnitude of 0.012229. This is the response of that matrix alone.

The existing [monotonic fit](m6_wall_law_calibration.py.md) was extended to the web with a Bn search interval of 0.5–1.49. The input threshold 42.6151 MPa and Bn 1.221077 produce the intended 45.000 MPa peak at 0.002683 strain. At 2,000 equal increments per target strain, peaks for both confined cards were 63.189 and 65.244 MPa. All three peak stresses were within 0.000001 MPa of target. Peak strains agreed within one increment. At 1,000 increments the web had a small temporary dip from 42.6555 to 42.6364 MPa near the threshold. The report retains this coarse check. One monotonic peak cannot establish cyclic equivalence.

## Results on OpenSeesPy 3.8.0

Newton uses UmfPack, Transformation constraints and a mixed-unit NormUnbalance tolerance of 10⁻⁵ with a 24-iteration cap. Each test stops on the first rejected step. The solver may return a test counter of 25 on failure. No retries, artificial stiffness or tolerance changes are used. After commitment the script checks reactions on every free DOF, resultant force and resultant moment about the centre of the fixed base. Moment includes both nodal moments and position cross force. The diagnostic residual screen uses 10⁻⁴ kN for force and 10⁻³ kN m for moment. These are comparison thresholds only.

### Common motion through 2.20 s

The 220 original increments are common to the four variants that passed gravity. This endpoint was chosen after preliminary trials to compare equal work before early rejections. Four fresh runs rotate the variant order. The script checks every signed record for repeatability. Time below is the median sum of native `analyze(1)` calls including gravity. The report also gives total stepping time with reaction sampling. Timing excludes source checks and assembly.

| Area | Variant | Gravity shortening, mm | Peak absolute shear, kN | Signed lateral work, kN m | Iterations | Solve, s |
|---|---|---:|---:|---:|---:|---:|
| 407 | direct | 0.04855 | 445.93 | 0.0565 | 627 | 0.435 |
| 407 | matched | 0.05323 | 439.62 | 0.0487 | 623 | 0.416 |
| 407 | fitted | 0.05331 | 440.85 | 0.0481 | 367 | 0.244 |
| 407 | split | 0.05320 | 468.53 | 0.0578 | 635 | 0.485 |
| 426 | direct | 0.51560 | 973.31 | 0.6152 | 598 | 0.430 |
| 426 | matched | 0.56564 | 869.75 | 0.5389 | 597 | 0.415 |
| 426 | fitted | 0.56436 | 863.69 | 0.5362 | 356 | 0.238 |
| 426 | split | 0.57140 | 837.79 | 0.5143 | 622 | 0.461 |
| 556 | direct | 0.58236 | 978.35 | 0.6235 | 574 | 0.394 |
| 556 | matched | 0.63895 | 872.23 | 0.5437 | 568 | 0.377 |
| 556 | fitted | 0.63709 | 867.36 | 0.5406 | 342 | 0.228 |
| 556 | split | 0.64643 | 835.12 | 0.5137 | 579 | 0.415 |

The fitted case ran 1.65–1.75 times as fast as matched. Peak shear differed from matched by +0.280%, −0.697% and −0.558% respectively. Maximum instantaneous discrepancies divided by matched peak were 1.83%, 0.83% and 0.76%. Against Direct the fitted peak changes were −1.14%, −11.26% and −11.35%. Work uses signed trapezoidal integration of top reaction against imposed UX and includes recoverable energy.

For direct, matched and fitted, midpoint refinement changed common-station shear by at most 0.000044% of each coarse peak. Maximum free force was below 0.000009 kN, resultant force below 0.000021 kN and moment below 0.000025 kN m. The split variant already showed 0.885 kN resultant imbalance on 407. The all-FSAM case failed the first gravity increment on all cuts with an UmfPack numeric warning. The result concerns this concrete-only FSAM and external bar arrangement with these restraints.

### Longer motion through 3.30 s

Entries give the last committed source time in seconds for original spacing / half spacing. Only 3.300 indicates completion. Completion does not imply equilibrium.

| Area | direct | matched | fitted | split |
|---|---|---|---|---|
| 407 | 2.270 / 2.945 | 2.280 / 2.9925 | 2.370 / 2.990 | 2.280 / 2.950 |
| 426 | 3.105 / 3.130 | 2.740 / 3.140 | 2.740 / 3.140 | 2.740 / 2.740 |
| 556 | 3.300 / 3.300 | 3.300 / 3.300 | 2.740 / 3.300 | 3.300 / 2.8875 |

On 556, Direct peak shear changed by only −0.061% under refinement while the largest post-commit free force rose from 4.26 to 56.02 kN. Matched peaked at 2,048.37 and 2,048.40 kN with 1.55 and 1.54 kN free force discrepancies. Fitted completed only at half spacing, reaching 2,055.70 kN and 9.410 kN m signed lateral work with free force below 0.00001 kN. These differences warrant testing recorded boundary histories with adjacent wall and header restraint before considering a full run. Local timings cannot be scaled to tower runtime.
