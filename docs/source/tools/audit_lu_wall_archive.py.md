# Lu full-protocol wall archive audit

Run the first command from the repository root to inspect the archive as JSON. Use the second to publish byte copies in a fresh `LU_WALL_ARCHIVE` diagnostics case under an existing owner.

```sh
python tools/audit_lu_wall_archive.py
python tools/audit_lu_wall_archive.py --output-root /path/to/existing-output-owner
```

The audit checks the four archived artifacts against V167. The PNG matches the release digest exactly, and the three text files match after CRLF normalization. The managed run copies the exact checkout bytes into `02_RESULTS` and `04_FIGURES`. The report `02_RESULTS/Lu_Wall_Archive_Audit.json` records the digests, route status, observed history bounds and matrix reconciliation. A changed artifact stops publication. [Release manifest](../../../MANIFEST_V167.json)

The saved Lu run failed during cyclic loading and retained 796 finite samples. The displacement in the error matches the final saved sample, approximately `−0.050 mm`, with base shear `−69.432 kN`. The error does not identify the attempted next target. The 14-row matrix matches the JSON checks. Its `MEASURED_NOT_ACCEPTED` axial-equilibrium label has no numeric gravity result in the failed route. The original figure and report are retained for context. [Archived evidence](../../../Wall_Validation_Lu_Full/)

The audit records `PREFLIGHT_ONLY_NO_SOLVER_RUN` while preserving the historical route failure. Current diagnostic figures explicitly label partial curves and failed routes. The published overlay and the archived partial history provide no independent experimental acceptance or project transfer. [Wall diagnostics guide](../../programs/07_WALL_VALIDATION.md)
