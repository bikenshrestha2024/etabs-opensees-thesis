# Short diagnostic archives for L5R40

The publisher handles one finished and audited trial at a time. It reuses the registered Review 45 file selection, redaction, plate schedule, SHA-256 checks and deterministic ZIP format. The attached Excel and Word comparisons belong in the separate numbered review. Releasing a diagnostic does not establish acceptance of its members.

## Operation

Use the project interpreter from the main repository. Keep these scripts in the sibling outputs/Study46/Archive directory. The publisher checks the exact hashes of the existing Study 45 archiver and Depth650 results helper. It requires the original Windows working tree, lock, matrix, verified model receipts, completed data, signed cuts and channel audit. Use the controller's completed M5 audit first. Other layouts include their audit in the completed run.

```powershell
$python = 'D:/condaenvs/etabs_env312/python.exe'
$publisher = '../outputs/Study46/Archive/archive46.py'
$job = 'L5R40_M5_Kocaeli_YX_ULS_1'
& $python -u -B -X utf8 $publisher $job
& $python -u -B -X utf8 $publisher $job --publish
```

The first command checks eligibility offline. The second command streams source members into one Windows temporary file with delete-on-close enabled, checks the entire ZIP against source hashes and uploads to the existing release only when the exact asset name is absent. It then streams an independent readback through SHA-256 and verifies the byte count. Two small records persist under the job ID in Study46/Archive. Prepared.json pins the archive and source inventory. The file ending in .zip.verified.json records successful readback. Windows locks cover both publisher versions. No solver, queue, original file or prior archive is changed.

After interruption, use the same command. Complete receipts in either archive directory prevent another network transfer. An existing verified Study 45 ZIP stays where it is. A completed upload without a readback receipt is checked against the prepared digest and the source inventory. An interrupted or unproved readback needs another complete verification. A retry rebuilds a temporary ZIP only if the upload is missing or its local digest record is absent. Mismatched names, content, receipt fields, stale source hashes, invalid pending ledgers and incomplete legacy staging require investigation. The publisher never overwrites or deletes remote assets. It needs at least 2 GiB available RAM and 18 GiB free disk beyond the uncompressed source footprint and 128 MiB allowance for each new staging operation.

Run `test_archive46.py` in the same environment to exercise synthetic inputs and an in-memory release. The tests leave all production sources, prior receipts and GitHub untouched.

## Storage estimate

Storage46.csv uses the first verified M5 Kocaeli XY L5R40 diagnostic. There were 132 other planned windows totalling 843.0 s across all seven layouts. Free space at the check was 122,423,504,896 bytes. The projection charges all 132 windows in full, including the ongoing window.

* The completed attempt occupied 637,138,764 bytes and its audit 148,854 bytes. The existing verified ZIP occupied 392,092,008 bytes.
* Signed cuts occupied 227,617,288 bytes for 3,161 states, or 72,008 bytes per state. Eighteen principal CSV histories totalled 131,945,307 bytes. Both terms scale with the accepted count, including an initial state per interval. The observed case had 3,160 accepted steps against 3,000 nominal steps at 0.0025 s.
* The sampled member file used 145,035,232 bytes for 376 snapshots. The projection charges one initial snapshot plus 50 per second. The remainder of 132,689,791 bytes per window is held constant. For the FVD layouts the estimate additionally allows 256 bytes per device and accepted state across 19 windows of 121.5 s total per layout, with 20, 20 and 40 devices. No discount is taken for the smaller brace count.
* The historical compressed fraction estimates the cost of retaining another local ZIP for every job. The temporary staging allowance uses the longest 12.5 s window, 40 devices and 128 MiB extra. The margins already subtract the 18 GiB reserve.

At the observed step rate, temporary staging leaves about 24.81 GiB above the reserve. Local ZIP retention would exceed that reserve by about 17.25 GiB. These are planning estimates based on a single case. Adaptive timesteps, output precision, model size, other studies and system disk usage can change the available margin. Recheck the real gates at each admission.
