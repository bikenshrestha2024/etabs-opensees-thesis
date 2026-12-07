# lot_comparison.py

Compare one conventional, one FVD, and one BRB Stage 38 research run for a single registered Soil C pair and one variant and limit state. Supply the actual directories that contain `DIRECT_EXISTING_NLTHA_STATUS.json`, `RunConfig.json`, `isolated_model/`, and `XY/` and `YX/`. Managed runs normally place these under `02_RESULTS`.

```powershell
python -m components.nonlinear_time_history.lot_comparison `
  "path/to/conventional/02_RESULTS" "path/to/fvd/02_RESULTS" "path/to/brb/02_RESULTS" `
  --output "path/to/comparison.csv"
```

The comparison requires the full-duration Stage 38 numerical-screen status. It reopens both accepted histories and checks their original hashes, case summaries, completion gates, and bidirectional input command evidence. The locked A/B fingerprint comes from the committed waveform register and the staged input evidence. The reader can work after the original waveform paths are unavailable. It does not change model, motion, or result files.

All lots must use the same explicit variant ID and staged source file set and content except for `OpenSees_Element_Overrides_V125.json`. Project IDs such as `THIRD_STOREY_STEEL` are valid. The conventional model has no active FVD or BRB. The FVD and BRB lots each need their corresponding active overrides on source braces. The CSV reports the active counts and solver tags. If the FVD and BRB placements differ, such as outermost FVDs compared with BRBs at all selected locations, the comparison measures the combined effect of device type and placement. The reader also compares the 32 support tags, supplemental geometry and reinforcement identity, structural material settings, damping method and ratio, and transient controls. Rayleigh coefficients can differ when each model's modal frequencies differ.

The CSV contains a row per metric and orientation. It reports absolute peaks for roof displacement in m, interstorey drift as a ratio, base shear in kN, and roof torsion in rad. A negative signed percentage means a decrease from the conventional magnitude. The percentage stays blank when the conventional magnitude is zero. Each row includes local paths and SHA-256 digests for its accepted histories and case summaries. Supplemental links cover storey and component envelopes, device histories and demands, component coverage and curves, synchronized base shear and roof displacement, and the support gravity state. Links appear only when the checked case summary records their digests and the files match. A bound file that changed or disappeared blocks the comparison. Older unbound recorder fields are blank. The CSV destination must be new and outside all three evidence folders.

To compare signed storey and component envelopes, use the same command with `--table envelopes` and a different output filename. This joins exact story/direction/quantity pairs and exact source namespace, object, solver tag and component channel. The table includes each lot's minimum, maximum and corresponding accepted times. Unmeasured or replaced channels remain blank and carry `PARTIAL` coverage. Replacement-device histories remain separate because their response channels differ from retained brace channels.

The reader checks consistency of saved numerical evidence for the selected pair. It does not provide experimental qualification, ETABS equivalence, code acceptance, or a multi-record design conclusion.

[Stage 38 source guide](direct_existing_model.py.md) · [Source handoff](source_model_handoff.py.md) · [Acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)
