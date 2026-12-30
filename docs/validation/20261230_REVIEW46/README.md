# Reproduce the M5 comparison

Run `python -B docs/validation/20261230_REVIEW46/verify46.py` in the checkout with assertions enabled. The offline verifier checks the report index, every evidence digest, section assignments, member arithmetic, diagnostic identities, 38 IFC digests and 292 workbook formula caches. No worker or network connection is needed.

## Data and scope

The matching input is Review 45's [M5 Kocaeli XY short history](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_L5R40_M5_Kocaeli_XY_ULS_1_263b8a7725d1.zip). Its parent model starts with a6a4ca9b. The main study remains independent. ComparisonPlan.csv pairs the 19 M5 motion intervals with A and B for validation only. Never treat the 38 plan rows as completed analyses. The matched braces at storeys 13 and 25 are counted by their upper floor.

Pair46_Models.zip holds compressed OpenSees input snapshots. Pair46_Files.csv identifies the archive and original file digests. In each config, three local path prefixes use `${WORKSPACE}` as a portability token. The models themselves retain their original hashes. The token refers to the parent of the checkout and its value must use JSON escaping. Keep the original verified working copies for the local runner. Pair46_IFC.zip holds IFC2x3 drawings for coordination. Original Revit files stay unchanged.

## Calculation

Use the main project interpreter on the original analysis host with this folder copied to the sibling outputs/Study46 directory. The scripts rely on the checked Study33, Study40, Study42 and Study45 sources, the local analysis cases and the exact model identities. Never overwrite a numbered review.

1. Run trials46.py with a fresh output path to reproduce Pair. The 33 parent combinations supply 17 grouped families. The calculations hold the forces fixed, replace the expected brace pull and capacity, then evaluate 1,778 beam zones for each method. The receiver moment capacities use existing bar coordinates and the new concrete width. The link and torsion checks include the original corner centroid spacing. Beam maxima include links, pitch, outer legs, flexure, shear with torsion and mechanism. A pitch of exactly one can govern. ColumnFrames and JointDetails use option B with the original columns and frozen elastic actions.
2. member_pair.py joins by beam and zone, checks identical assignments between variants, then counts distinct braces. See the Wall, Columns, Hinges and Devices methods for simultaneous samples, extrema bounds and idealized assumptions. The alternatives in those folders are independent comparisons.
3. BuildPair/build_pair.py builds fresh single-layout geometry and loads. The v1 table is the assembly receipt. ifc46.py checks the paired exports. plan46.py verifies the motion list. package46.py creates the two compact archives.
4. BuildPair/elastic_pair.py is specific to this Windows study host. It checks model and engine identity, native section inventory, 32 physical supports, TBI and brace properties before admission. The finite serial batch and its continuation are historical launch records. Do not repeat a reserved phase. Response/response46.py reads only closed receipts and keeps the parent, A and B distinct. matched46.py with L5R40 reproduces the original four beam flags. With A or B it requires verified spectra and uses the corresponding native actions. A fresh member extraction can be saved once with --save. It omits all parent history ratios.
5. dashboard46.py creates SizingTrials.csv. The Office generator uses the named report CSVs plus the Review 45 L5Published.csv. Run report.py with that directory, render.mjs with the bundled dependencies and pack.py with the spreadsheet tools. Archive/archive46.py supports temporary staging and readback of future completed L5 windows. No source history is deleted.

## Recorder scope

Use the [OpenSeesPy element recorder](https://openseespydoc.readthedocs.io/en/latest/src/elementRecorder.html) and [eleResponse](https://openseespydoc.readthedocs.io/en/latest/src/eleResponse.html) for element-specific channels. Recorder/pmm_steps.py implements an opt-in full-clock recorder for simultaneous column end forces on a fresh M5 run. It needs a matched worker and validation against the solver clock. It cannot fill gaps in an earlier run. The [viscous damper model](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) has a series spring and dashpot. Distinguish terminal travel from internal piston travel.

