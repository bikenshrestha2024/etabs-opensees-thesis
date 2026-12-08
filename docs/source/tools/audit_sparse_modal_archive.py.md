# V160 sparse modal archive audit

Run the audit from the repository root. The first command prints JSON. The second writes a new managed diagnostics case and prints its path.

```sh
python tools/audit_sparse_modal_archive.py
python tools/audit_sparse_modal_archive.py --output-root /path/to/existing-output-owner
```

The audit matches all five V160 files and the migrated release note against the V167 manifest. The checkout matches the release after CRLF normalization. The audit records both hashes and copies the exact checked-out bytes into `01_LOGS`, `02_RESULTS`, and `06_REVIEW`. An altered file stops publication. The case manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. [Release manifest](../../../MANIFEST_V167.json)

All three saved logs report 40 PythonSparse modes on 37,650 active equations. The release note identifies the frozen preload cases as ULS and SLS. The standalone native log has no saved gravity checkpoint or explicit limit state. The preloaded logs report horizontal participating mass of 91.27% and 90.76% for ULS and 91.72% and 93.33% for SLS. The audit stores the full logged precision. Its four saved targeted checks include the small-model sparse/native error and the two-storey ESM hand case. The regression log records nine historical passes. [V160 release note](../../../archive/previous_versions/START_HERE/START_HERE_V160.md)

The two saved preloads use `AS_CONFIGURED` with `Live = 0.3` and `Roof Live = 0.0`. Both print the applied load and total support reaction as `286447.788933 kN` and report an equilibrium error of `5.79135e-12%`. The printed totals have insufficient precision to reconstruct that error exactly. These records describe global preload balance. Full `1.0D + 1.0L` gravity comparison, NBC seismic weight, pointwise reactions, and same-source ETABS modal equivalence retain separate acceptance gates. The archive contains no source-model hashes, eigenvalue or mode-shape tables, or full MRSM or earthquake histories. [Archived evidence](../../../Verification_V160/)
