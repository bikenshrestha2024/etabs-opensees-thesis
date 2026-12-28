# Reproduce the P36 member and axial study

[Excel, Word and CSVs](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_CHECKS/README.md) · [Receiving beams](Axial18/README.md) · [Damper work](FVD18/FVD_work.md) · [Original trial](../20261228_TAPER17/README.md)

Run `python -B docs/validation/20261228_MEMBER18/verify.py` from the repository root to compare the 16 GitHub archives, manifests, model identities, times, member rows, device peaks, work totals, 80 paired beam replays and M0 SLS actions. It uses NumPy and reads only the local checkout.

## Rebuild from original completed files

The offline verifier needs no local queue. To repeat the extractions, retain the original output layout, the installed model, registered inputs, accepted histories and local queue receipts. Use a separate working copy of these folders. Restore the matching archive from Windows.csv if a history was offloaded. Use one numerical thread and the same OpenSees version given in the axial source file.

1. From the checkout run `Member18/member_checks.py --repo . --cases ../outputs/Depth650_4000/Cases --output ../outputs/Member18/MemberChecks.csv` using Python. For an unpublished window use its completed folder with `--completed`. The 16th row set used that route. The offline verifier now matches all 16 archives. The row location is the controlling object for each check. The current snapshots in Studio and Excel are identical.
2. Run `Axial18/replay.py --case ../outputs/Depth650_4000/Cases/M6 --output ../outputs/Axial18`. Use `FVD18/fvd_work.py` with the Cases folder, prior LP17 data folder and a fresh FVD18 output folder. Source hashes and rotation samples are preserved here. The prior LP17 workbook data are in [Taper17](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17/README.md).
3. Copy Study18 and LP12_work to the output parent. Run `Study18/combine.py` from that parent with the original completed folders in place. This joins exact runs and 80 native bar strain rows. A CSV of assembly values or a screenshot alone cannot substitute for the histories.
4. In LP12_work, `tabs18.py` exports the snapshot tables. `ver18.mjs` takes the artifact runtime directory, `pkg18.py` takes the spreadsheet tools directory and `doc18.py` produces the Word report. These are dated generators for the 16-window cut. Future updates should recalculate the sample counts and revise the narrative. Reindex the report files and reload the Studio tab. Keep prior cuts in Git.

## Separate whole-building comparisons

The [96-mode M0 ULS archive](Taper17/M0_ULS_modal96.zip) includes modal tables, story shapes and the solver JSON with a portable relative path to the shapes. Both directions now satisfy the modal mass screen. The [M0 SLS archive](Taper17/M0_SLS_spectra.zip) contains six response-spectrum cases including the drift and modal force equilibrium records. The two archives cover different limit states. The higher-mode ULS spectrum is still in progress.

`Study18/global_pair.py inspect` compared M6 Loma Prieta XY and YX at the solver boundary. It checked the case and configuration, the record hashes, reinforcement, walls, FVD list and other settings. The two identity JSONs record the sole physical change. The `watch` mode requires the isolated output paths to be unused and waits for measured headroom. Never start a duplicate monitor. No global response at axial ratio 1.0 is claimed in the snapshot.

The M0 Taper17 study retains the lower four plates of 55, 55, 45 and 45 mm. [First-order combination data](Taper17/FirstOrderBasis.json) and [SLS combination evidence](Taper17/M0_SLS_actions.zip) are separate from the gravity-preloaded modal case. The unrounded ULS Y mass at 48 modes is 90.000728% in the first-order analysis and 89.999159% with gravity preload. Neither the hinge screens nor the first-order results replace that spectrum calculation.

The dated continuation scripts in Study18 require this specific isolated Taper17 workspace, attempt names and the controller PID file. They are recovery records for the original machine. The 40-mode directories were retained, with linear combination subfolders kept in the case. The 48-mode attempt repeats drift, modes and spectra. The subsequent retry preserves the 48-mode ULS evidence, reuses the verified drift and requests additional modes before rerunning the spectrum. All seven live P36 queue workers and their controls are separate. No code in Studio automatically approves a model change.
