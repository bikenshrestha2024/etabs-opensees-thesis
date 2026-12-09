# Short wall results archive audit

Run from the repository root. The first command prints the audit as JSON. The second creates a fresh `WALL_RESULTS_ARCHIVE` diagnostics case under an existing output owner.

```sh
python tools/audit_wall_results_archive.py
python tools/audit_wall_results_archive.py --output-root /path/to/existing-output-owner
```

The audit verifies all five artifacts against V167. The figure matches exactly, and the four text files match after CRLF normalization. It reconciles the 14-row matrix with the JSON and checks finite histories and the reported sample counts. The managed case copies the exact checkout bytes into `02_RESULTS` and `04_FIGURES` and records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. Use **Open saved report** in the wall viewer and select the managed case or its `02_RESULTS` folder. [Archived evidence](../../../Wall_Validation_Results/) · [Release manifest](../../../MANIFEST_V167.json)

The two archived routes report `NUMERICAL_SMOKE_COMPLETED`, with 10 E-SFI samples and 41 Lu samples. Their curves, matrix, and figure match the V150 wall artifacts byte for byte. The reports have different timestamps and elapsed times. The saved Lu source digest is a legacy digest listed in the specimen manifest. Keep it with this report when comparing with newer runs, which also log the exact checkout source and specimen-manifest digests. [V150 archive audit](audit_material_validation_archive.py.md) · [Specimen manifest](../../../wall_validation_sources/SOURCE_MANIFEST.json)

This archive establishes saved numerical diagnostic outcomes. The E-SFI curve is from a short PEER-material patch and the Lu curve is from the short protocol. Independent specimen acceptance and project transfer remain unverified. [Wall diagnostics guide](../../programs/07_WALL_VALIDATION.md)
