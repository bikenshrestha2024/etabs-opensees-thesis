# M6 Direct wall material audit

At e0f7eb95 the NBC constants file also exports the central factor tables.
The material register imports only GRAVITY_M_S2 from it. That definition is
unchanged. The reader recognises this one pair of reviewed LF-normalized hashes
in addition to exact equality. The aggregate worker and archive lock still
applies. Any further difference requires another review.

Run from the portable checkout using Python 3.11 or newer. Set `M6_OPENING_ROOT` to the case directory named `M6_Edge_Kobe` and `KOBE_WORKER_REPO` to the pinned source checkout used by Direct. Keep the original relative layout of One_Metre, RevisionDriver and the Export 5 detailing files.

```powershell
$direct = Join-Path $env:M6_OPENING_ROOT "Load_Path/Step_Trials/Direct"
python -B -m tools.kobe_recovery.m6_wall_audit $direct --worker-repo $env:KOBE_WORKER_REPO
python -B -m pytest -q -p no:cacheprovider tests/test_m6_wall_audit.py
```

The first command prints JSON. Add `--write` to create `Window_245_345/Wall_Audit.json` once under Direct. The directory must already exist. An existing report is preserved. The audit reads no growing response histories, imports no private builder and starts no solver. The private integration test runs only with both environment variables set.

## What the saved evidence establishes

The expected result is **WALL_INPUT_DISCREPANCY**. Successful execution means the finding reproduced. It gives no approval of material properties or structural performance.

| Quantity | Generic V161 assignment | Replacement factory, derived |
|---|---:|---:|
| Web and outer concrete compression magnitude, MPa | 45.000 | 55.779 |
| Web and outer concrete modulus, MPa | 33,541.02 | 37,253.87 |
| Distributed bar yield strength, MPa | 415.000 | 402.725 |
| Horizontal reinforcement ratio | 0.008378 | 0.007400 |
| Vertical reinforcement ratio | 0.005236 | 0.007400 |
| Equivalent total steel thickness, mm | 8.16814 | 8.88000 |

The saved assignment matches the demand file's wall overrides. The reviewed `RevisionDriver/history.py` build path separately calls `peer_single_source()` for the replacement shell layers. The audit calls that [card factory](../../components/nonlinear_time_history/material_source_sets.py) after comparing the local source and cards with the pinned worker, allowing only CRLF normalization. See the [frame and wall review](M6_FRAME_WALL_REVIEW.md) for the layer construction and its limits.

**Independent section check.** For each of 3,000 boundary panels the 600 mm total less the effective confined core and both outer concrete layers leaves 8.88 mm. This matches 600 times the sum of the two derived steel ratios. Only the combined steel thickness follows from that subtraction. The split by direction, web properties and steel yield strength depend on the reviewed source. The separate cage trials use 36 MPa nominal cylinder strength and 415 MPa hoop yield strength. All 275 ultimate compression strain entries are blank. The audit checks core depth against cage fraction times panel coverage times thickness, peak stress, strain, initial modulus and the compression shape against the recorded inputs.

**Area check.** Per orientation, 275 source walls contain 3,000 boundary and 1,250 web panels after excluding the 100 replacement lintel objects. The rectangular panels total 3,230 m² on one face. Width-weighted boundary strips total 1,292 m². The `areas` entries compare those strips with sums of interval width times height on each source wall of the predecessor mesh. This checks conservation by wall. Equal areas alone cannot verify strip placement.

## Evidence boundary

Each assembly receipt must match its orientation, M6 scope, panel counts and the named source, model and demand hashes. Six common files must be byte-identical across XY and YX. Their hashes appear once in `sha256`. Each orientation's assembly receipt has a separate hash. The aggregate `LOCK` pins this reviewed set using SHA-256 of the sorted JSON digest map. Missing files, a different source or mesh, altered receipts or inconsistent section data stop the audit. The compact geometry reader is specific to this locked V118 serialization. Review any replacement set separately before adopting a new fingerprint.

Some helper files can only be pinned as found during this audit. The archived receipts lack a complete historical dependency manifest, an original EDB digest and a runtime trace of every material argument. For a future run capture the final layer tags, material argument vectors, thicknesses and all builder digests at assembly. The finding cannot establish a cause of rejected steps or quantify a response change.
