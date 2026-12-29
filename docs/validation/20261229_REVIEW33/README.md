# Trial F evidence

Review 33 contains seven model receipts, seven compressed frame schedules, the new held job list, the P36 Gorkha section audit and M2 combination provenance. The [reports](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_33/README.md) identify the assumptions and open checks. Case exports and private paths remain in the isolated study directory. The previous two IFC archives are unchanged.

Run `python -B docs/validation/20261229_REVIEW33/verify33.py` to check the public files. The signed force rows can be regenerated from the native archive with [gorkha.py](../../../tools/preview50_wall/gorkha.py). Follow [the sizing guide](../../../tools/preview50_sizing/README.md) for assembling the geometry, verifying load ledgers and screening the cages, and [the queue guide](../../../tools/preview50_queue/README.md) for binding and resource checks. Never point the production P36 executable at Trial F.

The reproducible Office source is under Office. In a scratch directory place the published CSVs under Office/Release and GorkhaCut.json under Wall. Run report.py from Office with python-docx, render.mjs with the artifact-tool dependency root and pack.py with the spreadsheet validation tool root. Readback JSONs record streamed verification of individual published assets. Full binary histories are stored once in the separate GitHub release.

## After the M2 snapshot

The Preview50 controller moved on to M3. At the [two-stage checkpoint](M3Progress.csv) the 32 physical reactions summed to 354,486.20 kN, matching full gravity. All [six load terms](M3LoadPath.csv) balanced. M4 was still waiting. M3 and M4 have no new member comparison in the snapshot. The separate P36 publisher advanced to 35 uploaded intervals. Readback includes both the M0 Chi-Chi YX and M6 Chi-Chi XY result archives and corresponding Office files.
