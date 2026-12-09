# V133 synthetic time-history archive audit

Run from the repository root. The first command prints the verified index, the second saves it to a new diagnostics case, and the third includes byte-verified copies.

```sh
python tools/audit_synthetic_worked_example_archive.py
python tools/audit_synthetic_worked_example_archive.py --output-root /path/to/existing-output-owner
python tools/audit_synthetic_worked_example_archive.py --output-root /path/to/existing-output-owner --copy-artifacts
```

The standard case is `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V133_ARCHIVE/<run-id>/`. Its manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. Find the index in `02_RESULTS/Synthetic_Worked_Example_Archive_Audit.json`. The index lists release and checkout checksums and relative locations. A full publication records each verified copy under `published_path`. [Output standard](../../OUTPUT_FOLDER_STANDARD.md)

| Folder | Evidence in a full copy |
|---|---|
| `01_LOGS` | The three original transient logs |
| `02_RESULTS` | Histories and adjacent recorder metadata, summaries and per-motion performance files grouped by the three archived configurations |
| `05_COMPARISONS` | The saved comparison of the V132 and V133 synthetic linear summaries |
| `06_REVIEW` | README, GUI snapshots, processing sidecars and workload estimates |

For history inspection, select the copied `02_RESULTS` directory. The existing history viewer then offers the three configuration folders as separate scopes. Select a scope before reviewing repeated nonlinear motion names. Playback requires matching model geometry, which is absent from the archive. [History viewer](../components/ui/history_inspection.py.md)

## Findings

- All 40 files match the V167 release. On an LF checkout, the release checks pass after CRLF normalization. All nine processing sidecars report the release byte counts. The archived absolute paths remain in the copied originals. The new index uses relative paths. [Archive](../../../Worked_Example_V133/) · [Release manifest](../../../MANIFEST_V167.json)
- The full-model ULS linear setup has nine samples per orientation over 0.045 s. The one-storey SLS fixture has 114 samples per orientation over 0.5 s in both committed-stiffness Rayleigh and initial-eigenbasis modal damping configurations. The audit checks finite, strictly increasing histories, timestep bounds, the expected synthetic endpoints, and agreement between the CSV peaks, summaries, performance reports and archived log completions.
- The archived linear comparison reconciles eight values against both saved summaries. The largest absolute roof displacement difference is approximately 1.52 × 10⁻²⁰ m. The four recorded peak story drift ratios agree. This establishes consistency for those stored synthetic quantities. [V132 archive review](audit_worked_example_archive.py.md)
- The committed-stiffness history metadata omits `status` in both orientations. The index records `UNRECORDED` for those two sidecars and retains the separate completion status from the historical logs and performance reports. Both nonlinear configurations report `REVIEW` on the two drift axes, and their referenced readiness manifests are absent.
- Use the recorded synthetic motion IDs when interpreting the summaries. The generic SeismoMatch description does not identify these inputs. The archive supports software diagnostics. Native replay, building acceptance and material calibration remain unverified.
