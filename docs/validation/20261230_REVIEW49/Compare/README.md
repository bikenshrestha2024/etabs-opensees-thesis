# M5 Gorkha XY comparison

Run from the checkout with the local Python 3.12 environment. Use the first command to prepare the combined comparison and concurrent sampled column calculations after both finish. It returns 2 without writing if either run is pending. It rejects a pre-existing destination. Use the second command for the read-only response check alone.

```powershell
python -B docs/validation/20261230_REVIEW49/Compare/finish49.py ../outputs/Study49/GorkhaXY
python -B docs/validation/20261230_REVIEW49/Compare/compare49.py ../outputs
```

The second command prints JSON and reads the evidence without writing. Neither command launches a solver, changes a reservation or writes into a run. Both require the existing study tree, original local ground motion paths and checkout. The comparison imports the Study42 recorder audit and Study45 signed cut calculator after checking their digests.

* Exit 2 gives `PENDING`. The pinned inputs and assignments were checked. The script stops before loading any histories when either completion receipt is missing. [Pending.json](Pending.json) is the original preflight, without progress estimates.
* Exit 1 indicates an error. Investigate the evidence before consuming any output.
* Exit 0 gives `DIAGNOSTIC_COMPARED`. The finished histories share the same short motion and analysis settings. Each run retains its own solver clock and model. Group peaks may occur at different times or members. The signed comparison matches accepted states within 1 ns at identical cuts without interpolation. A missing coincident step remains marked.

## Coverage and meaning

The input identities bind the L5R40 control and **first** OutriggerBeamsT1 M5 reinforcement. The common-bar variant has another identity. The 41.785 to 49.285 s interval uses 55 mm steel plates at storeys 1 to 5 and 36 mm above within a 600 mm wall. The two models change 56 receiver beams in 168 zones, and 110 pier cages. Results cannot be attributed to beams alone.

The screen calculations follow Study45/Members/screen45.py with each trial's actual header map and reinforcement. The three side-bar rows in each frozen beam section consist of two bars per row in the middle two thirds of the depth. Longitudinal reinforcement includes one or two outer rows per face, including 16 to 25 mm bars. Use the area-weighted face centroid. This rule is scoped to the two frozen schedules. The L5 control reproduces all archived Kocaeli YX check maxima. Native nearest-bar requests can miss main reinforcement. The predicted side-bar requests list identifies affected elements. Material first-yield times are proxy events and remain separate from bar-envelope ratios.

The numerical inventory covers 3,300 beam segments in 750 members, 450 columns, 112 braces, 100 coupling beams, 3,200 wall panels, 225 piers, 375 signed cuts, 50 directional storey shear checks and drift. FVD is absent in M5. Each brace pair's vertical projection uses simultaneous axial demand along the original chord, positive down. Its full-step peak and its sampled peak have separate timestamps. The two receiver segments use the sampled timestamp, with local VY and VZ at I and T at J. This is a proxy for vertical unbalance. It cannot establish joint equilibrium. Signed plate, net concrete and link shear are reported together at the governing pier instant. The independent column PMM assessment remains separate.

All evidence here is diagnostic. No full motion, model equivalence, laboratory validation or code acceptance is inferred. The original case metadata lacks source EDB identification. Keep model kN, m, s and normalized ratios distinct from percentages.

## Reproduction checks

Run `python -B test_compare49.py` using the script's path. To include the archived YX readback, set `$env:REPLAY49='1'` for the test process. Ten synthetic tests and the archived control passed. The control reproduced all 28 member-group maxima and counts, 39,409 member rows, 2,359 accepted states and signed pier ratio 0.6825772189. The same-history timing comparison returned zero change. A complete two-run Gorkha comparison still needs both completion receipts.
