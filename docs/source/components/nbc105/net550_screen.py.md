# Common550 trial verification

[The audit](../../../../components/nbc105/net550_screen.py) separates the gross and net wall trials. The model and configuration hashes are identical between them. Each combination must carry the selected concrete convention, match its source hashes and belong to the same logged run as the other cases for that layout. The audit checks all 343 numerical cases, including the files for both member ends. The gravity summary comes from the corresponding gravity log. A failed load-path job remains visible separately even when the gravity and combination files verify.

| Command from the repository | Scope |
| --- | --- |
| `python -m components.nbc105.net550_screen ../outputs` | Only the gross common design dated `20261226_223525` and receipts with no wall correction |
| `python -m components.nbc105.net550_screen ../outputs --corrected --inventory` | Per-layout receipt counts and available design timestamps, without writing |
| `python -m components.nbc105.net550_screen ../outputs --corrected` | Only receipts with `wall_concrete=BESIDE_PLATE` and one newer common schedule with 564 mm RC in every 600 mm wall |

Gross evidence comes from `Slab_Transfer_550/WallCheck` and `Path`, including the frozen design hash and the DKGQ helper. For corrected results, the live solver and plate fingerprints must match those in `Corrected/WallCheck`. All seven layouts must share solver and nonlinear panel fingerprints. The bar-selection code can change between exports, so the summary keeps separate hashes in `design_tool_sha256` and a `design_tool_mismatch` flag. Confirm the actual runtime that generated the schedules before relying on a common reinforcement result. Shared model hashes alone cannot establish that history.

The command only creates a missing `Screen/Summary.json` under the appropriate trial directory. The corrected destination is `Slab_Transfer_550/Corrected/Screen`. If the file already exists it prints the newly verified summary and preserves the earlier file. The diagnostic remains on hold for engineering review.

The 20261226_223525 snapshot uses 140 mm ShellDKGQ floors and TBI coupling elements. The linear builder superimposes 36 mm steel on full-thickness 600 mm cracked concrete. The receipt's optional plate study field is empty. See [the elastic overlay](../../../../components/nonlinear_time_history/wall_steel_plates.py) and [the model builder](../../../../components/model/assembly.py). This is a first-order whole-building result, independent of the 25% frame check. The stored damper rows come from the reduced study. An archive flag for elastic histories does not establish nonlinear performance.

## Preliminary corrected schedule

The corrected inventory in `Corrected/CombinationInventory.csv` lists all 343 verified numerical cases independently of the bars. The preliminary `Corrected/Screen/Summary.json` uses design `20261226_230155`. Its seven common RC schedules match, with 564 mm of concrete plus 36 mm of steel. All seven archives report zero primary member flags, exclude elastic histories and retain approval false. The peak beam ratio is 0.999872 for 802. Coupling beam X12_Z17.5_gap14-16 reaches 0.999647, and M1 brace 1232 reaches 0.886650. The separate IS comparison flags 10 pier rows and 72 coupling beams. The uncapped adjacent-member comparison flags 142 beam zones and 36 columns.

M2 and M4 each recorded a load-path error while reading brace forces. Their independent gravity, combination and Rayleigh jobs completed. Later `Gravity_Load_Path.csv` files for M2 at 22:56:41 and M4 at 23:02:56 on 26 December 2026 contain five PASS rows each. The CSVs lack job hashes, so they cannot supersede the logged run statuses.

The exported M0–M3 bar-selection code `b68a74d3` has no mesh multiplier. M4–M6 code `70e81eab` includes `MESH_MOMENT=1.005` in beam-face selection. Verify the generator actually used for the common schedule and check local mesh sensitivity before adoption. No result here establishes approval, net nonlinear performance or anchorage adequacy.

## Reversing beam faces and brace pull

The calculation retains the saved gravity, support convention, torque and larger of analysis and mechanism shears. It checks the saved link area for both tension faces by [the section routines](../../../../components/nbc105/rc_section_design.py). See NBC 105:2025 Annex A §4.1.3 and IS 456:2000 §§40–41. The reported peak stress and peak required hoop area can occur in separate rows. This screen does not check development, bearing, bar congestion or independent torsion detailing.

For each of 56 inverted V apexes, the projected nominal yield is 345 MPa times the CHS area times 3.8 / √(3² + 3.8²). The residual fraction follows from the archived pull. At 54% residual, all 1,786 equivalent shear stresses reproduce their saved values. At 30%, all 56 apex moments and 168 beam-zone stresses exceed their limits. These comparisons keep the bar schedules and other actions fixed. The 30% sensitivity uses nominal yield for both legs. ANSI/AISC 341-22 §F2.3, printed p. 9.1-69, uses expected tension RyFyAg and a maximum post-buckling resistance of 30% of expected compression. Verify system applicability and calculate those quantities separately.

The uncapped NBC Annex B §6.2 comparison uses 2.75E and retains the archive ceiling of 9.99 on reported use. The IS 16700:2023 §8.5.8 comparison is independent. Count RC flags once per common schedule. Local pier aspect ratios and end ratios remain review items. No output authorizes adoption or construction.

See [the audit tests](../../tests/test_net550_screen.py.md).

## Two-face envelope

The [230921 check](../../../validation/20261226_FLOOR550/Hoop_review.md) verifies a single shear factor over every archived zone. Allow only 1.00 or 1.02 on the maximum shear before adding torsion. Reverse-engineering the factor documents the saved stress, without validating mesh convergence. Archived schedules use the smaller steel area. New schedules marked `both_tension_faces` use the maximum face stress. Reject mixed rules. Independently recompute the provided area from diameter, leg count and spacing. The second face can govern even if it contains more steel.
