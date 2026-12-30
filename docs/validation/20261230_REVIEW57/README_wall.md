# Review 57 • Wall shear at the saved cuts

**Keep M45 as the baseline. The wall remains open.** The 0.90 value can be reproduced for horizontal steel in the elastic sizing routine. It does not settle the separate concrete shear limit or the nonlinear force split. Increasing horizontal reinforcement can improve the bar check. The available records do not establish that a thicker single plate reduces the peak RC demand enough.

## T3 reinforcement and elastic checks

The frozen [T3 table](../20261230_FINAL_SIZES/Tables/WallAndHeader.json) specifies Fe550 and 225 piers. The 600 mm gross walls have two curtains. Each boundary extends 0.2 times the pier length. Plate sizes come from the seven verified T3 model configurations. Dimensions are in mm.

| Storeys | Plate | Net RC | Vertical web per face | Horizontal per face | Bars per boundary on 2, 4 and 6 m piers | Hoops |
|---|---:|---:|---|---|---|---|
| 1–5 | 55 | 545 | Ø25 at 150 | Ø20 at 100 | 6, 12 and 18 Ø36 | Ø12 at 100 |
| 6–25 | 36 | 564 | Ø20 at 150 | Ø20 at 125 | 6, 12 and 18 Ø25 | Ø12 at 100 |

Ø36 occurs only at lower boundaries. [NBC 105:2025 Annex A §§5.1–5.4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=99) gives the diameter rule by thickness of the part. The lower bars fit the diameter limit on a combined 545 mm RC width. Treating each 272.5 mm leaf independently limits the diameter to 27.25 mm and excludes Ø36. The bar table alone does not establish an independent confined cage on either side of a continuous plate.

`WallSources57.csv` identifies 33 ULS and 16 SLS combinations per layout. `WallElastic57.csv` gives 1,575 pier checks. [held_walls](../20261230_OUTRIGGER_BEAMS/check_trials.py) retains the T3 areas and uses [design_walls](../../../components/nbc105/reinforcement_design.py) with the **500 MPa default** and horizontal steel sized at 99.9% of the RC shear ceiling. The controlling upper-storey ratio is 4,511.15 / 5,026.55 = **0.89747**. At that same target, taking 550 MPa gives 0.81588 and limiting shear credit to 415 MPa gives **1.08128**. The last choice is the study sensitivity. Ø20 at 100 through the upper storeys would reduce that ratio to 0.86503. Lower storeys already give 0.78970 with 415 MPa.

At the saved elastic shear demands the maximum RC shear ratio is 0.59825 and the maximum force divided by the concrete-plus-horizontal-bar resistance with 415 MPa credit is 0.63907. The default routine gives 0.71764 in-plane bending, 0.84315 weak-axis bending, 0.75861 end compression and a 0.42900 plate interaction proxy. The elastic plate multiplier is a steel-to-concrete stiffness ratio. A value above one is possible. MRSM component envelopes lack simultaneity. These are section checks on T3 elastic results.

## Signed building histories

[wall55.snapshots](../20261230_REVIEW55/wall55.py) verifies archived completion, identity, data hashes, channels, timing and six-component balance. The nine closed intervals cover T1 M0–M3 Loma Prieta XY, original T1 and B21 M5 Gorkha XY, L5R40 M5 Gorkha XY and L5R40 M5 Kocaeli XY and YX. None supplies a revised T3 building response. M4 and M6 have elastic coverage only here.

`WallComponents57.csv` has 3,375 cut records across 8,989,500 observations including initial states. Each record gives **simultaneous** signed kN and kNm on the RC, plate and shear link channels at the maximum absolute RC shear. Maxima of other checks in the row can occur at other times. Times use earthquake record seconds. The project comparison uses net RC width b = 600 − t, depth 0.8L, and RC limit 0.62√fck MPa. This applies the rectangular RC comparison to each component for research. The NBC provisions cited above do not prescribe a composite load split. The plate area is subtracted once. Nominal reinforcement areas remain constant. The 50 MPa column here means an M50 **grade** sensitivity. Changing the unconfined material input or confined boundary peak alone leaves the M45 code ceiling unchanged.

* At M2 Loma Prieta XY, storey 2, X12 at elevation 4 m, 8.365 s, the 4 m pier carries −13,700.67 kN. The RC share is −11,945.35 kN (87.19%), steel −1,755.31 kN (12.81%) and link zero. RC shear stress is 6.8494 MPa against 4.1591 MPa, ratio **1.64685**. M50 gives 1.56234. Across all histories the original M45 limit is exceeded at 40,635 observations in 378 cuts. Steel opposes RC in 17,986 of these observations.
* Holding this RC force fixed with the Review 56 storey 2 plate of 160 mm leaves 440 mm RC and reproduces **1.93517** for M50. The revised 150 mm plate leaves 450 mm RC and gives **1.99452** for M45. To meet 5,989.08 kN there, the RC would need to shed 5,956.27 kN. With total and link held fixed the other channel must carry at least 7,711.58 kN at that instant. This is a transfer requirement.
* With T3 bars at 415 MPa shear credit the frozen peak force divided by nominal concrete-plus-bar capacity reaches 1.71635. Ø20 at 100 throughout reduces this to 1.42244. Neither change raises the concrete ceiling. Where shear already exceeds the ceiling these ratios only diagnose the steel contribution. The largest fixed-force net width requirement is 906.17 mm at M3 storey 6.
* Applying T3 vertical steel at 550 MPa to saved RC axial forces and moments separately gives 6,523 observations outside the section curve and 15,587 finite moment ratios above one. Near the axial intercept the available moment tends to zero, so the finite maximum is ill-conditioned. The end check peaks at 2.07856 using 0.2N + |M|/(0.8L) with compression positive. The archived steel interaction reference remains 1.64333. No spare steel capacity is credited automatically to either RC comparison.

## Can the existing wall transfer enough shear?

`WallLines57.csv` sums three X piers at matching elevations and times before taking peaks. Even allowing ideal redistribution among all three, M0 Loma Prieta XY at 8.38 s has 20,867.03 kN RC demand on X12 at storey 2 against 14,506.89 kN total capacity. **6,360.14 kN** would need another load path at that instant. The opening width supplies no concrete.

`WallTangent57.csv` uses the same 600 mm envelope and proposed continuous plate schedule as [transfer57](transfer57.py). X uses 150/140/130/115/100/85 mm over storeys 1–3/4–5/6–13/14/15–18/19–25. Y uses 150/120/100/65/100 mm over 1–5/6–7/8–13/14–24/25. Plate yield is assumed 440 MPa at 150 mm and 335 MPa elsewhere. The plate shear reference 0.54 Fy t L assumes effective restraint. [ANSI/AISC 341-22 §H6.5](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) has separate system and stiffening requirements. The reference gives no proof of buckling restraint or combined resistance.

The [project model](../../../components/nonlinear_time_history/wall_steel_plates.py) places J2 [ASDShellQ4](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html) plate elements alongside net RC strips. Shared motion constrains displacement. [FSAM](https://openseespydoc.readthedocs.io/en/latest/src/FSAM.html) includes cyclic damage, aggregate interlock and dowel effects, so a shared displacement does not fix a constant force ratio.

Two local approximations hold the wall shear excluding links fixed at V = R + P. Gs = 200,000 / 2.6 MPa and Gc = 5,000√45 / 2.4 MPa. With β equal to one or one half, x = βGc b / (βGc b + Gs t). The same wall length cancels in this uniform membrane comparison.

1. The origin calculation takes RC = xV. On the original M3 storey 6 geometry it predicts 7,265.10 kN at the RC peak for full G and 5,766.01 kN at half G. The saved value is 12,060.35 kN.
2. The signed calculation retains each component's old stress as its starting point. For old widths b₀, t₀, take R* = R b/b₀, P* = P t/t₀, and Δ = V − R* − P*. A common strain increment gives R′ = R* + xΔ and P′ = P* + (1 − x)Δ. This returns the original forces at unchanged widths and verifies signed equilibrium at every state. The maximum absolute RC force over capacity is compared below.

| Calculation | Full G | Half G |
|---|---:|---:|
| Origin, 1.05 times actions | 1.36465 | 0.82845 |
| Signed increment, saved actions | 2.11555 | 1.91774 |
| Signed increment, 1.05 times actions | 2.22133 | 2.01363 |

Allowing x to take **any** value between zero and one gives a lower bound within the signed linearization. Use the distance from zero to the interval joining R* and R* + Δ. At M3 Loma Prieta XY, X6 storey 6 at 9.6475 s, R = +12,060.35 and P = −2,242.80 kN. With 130 mm plate, R* = +10,050.29 kN and Δ = +7,866.27 kN. Every such positive stiffness split leaves at least **1.60669** of the 6,255.27 kN RC limit. A further **3,795.03 kN** reduction is needed even at x = 0. This lower bound exceeds unity in 162 cuts. It applies only to the local stress-preserving linearization. Different deformation histories, damage, yielding and changes to the building response may change the result.

Keep the proposed plate and denser upper mesh as trial inputs only. A matched response must demonstrate the change in the RC load path and verify each component at the same time. In particular, check Loma Prieta XY at storeys 2 and 6 and the M5 Gorkha XY Y12 pier at storey 2. The 0.82845 origin result alone cannot close the wall.

## Replay

Use the main repository root with the existing T3, completed signed histories and review files in place. `--verify` checks all five CSVs without writing. Omitting it creates files only in a fresh output directory. No model construction, queue change or analysis is performed.

```powershell
D:/condaenvs/etabs_env312/python.exe -u -B -X utf8 docs/validation/20261230_REVIEW57/wall57.py ../outputs/Study57/Review --verify
```
