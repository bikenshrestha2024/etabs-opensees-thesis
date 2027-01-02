# Board 61 wall panel checks

[Audit source](../../../../../docs/validation/20270102_FORM46/wall_detail61.py) · [Saved project figures](../../../../validation/20261231_FINAL_RUNS/QuickResults/Sizes/Checks.csv) · [Wall and coupling force audit](wall_audit61.py.md)

Call `audit(outputs)` on the directory containing `OutriggerBeams/T3`. The function reads the 55 closed intervals in the frozen plate evidence. It verifies the identity, accepted count, time, reinforcement design, assignment, boundary manifest and model digests. It decodes node coordinates once per model and reads the two sampled wall strain channels from a read-only memory map. It starts no solver and returns seven comparisons per interval. **Matches** means that the published arithmetic is reproducible. It conveys no design approval.

| Project key | Evidence and comparison |
| --- | --- |
| `wall_core` | Native vertical compression at five panels in each of 3,200 shells. Each panel uses its own recorded web or boundary limit. The audit also compares the limit with the edge-selection logic and checks every shell's saved strain extrema and ratio. |
| `wall_aci_concrete` | First and last panel compression at sampled times against 0.005. The finding gives the independent all-step and all-panel maximum. |
| `wall_aci_bars` | First and last panel vertical tension at sampled times against 0.010. The audit compares the native vertical bar and panel extrema and reports the all-step SteelY peak. |
| `wall_shear_struts` | Compression in two recorded concrete struts per panel over the project's 0.0035 strain reference. |
| `wall_shear_bars` | Absolute horizontal bar strain against the project yield strain of 550 / 200,000. Each row also reports the ratio at the installed steel modulus. |
| `wall_shear_angle` | Sum of peak shell shear displacements times shell widths divided by pier area and by 0.006. Shell maxima can occur at different instants. |
| `wall_bars` | Minimum horizontal reinforcement for each pier inside the separate plate screen, using 0.0025 times gross thickness times spacing divided by the area of two curtain bars. This establishes minimum steel only. |

Every native envelope must have a valid minimum, maximum and absolute peak. The five-decimal publication comparison includes a half-unit allowance at the final digit. The `wall_core` intermediate in `Member_States.csv` uses six significant digits. For the observed ratios below one that adds up to 0.0000005 of rounding uncertainty, checked separately against the intermediate.

Across 880,000 panel-window comparisons the unconfined web governs the combined index in all 55 intervals. Web and confined boundary maxima are **0.275126** and **0.206667**. The two sampled vertical checks reach 0.412056 in compression and 0.230373 in tension. Independent native maxima reach 0.412223 and 0.230661. The stored comparison remains visible so that finer sampling and changes in panel scope can be distinguished.

The limits above are project reporting assumptions. The replay follows the saved model and its [wall demand calculations](../../../components/nonlinear_time_history/record_demands.py.md). The wall detailing and shear checks have separate roles under [NBC 105:2025 Annex A §§5.1–5.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=100). This audit does not settle the transfer path, restraint or anchorage.
