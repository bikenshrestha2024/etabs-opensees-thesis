# 36 — Original and matched ground-motion provenance

Use this optional source audit with the private original `.AT2` files and the matched Soil C files. It joins the project registers by event and A/B component, checks raw SHA-256, acceleration units, declared sample count and time step, and reports peak acceleration, duration change and differences in paired end times. The original files use acceleration in g, with time in seconds. [Original register](../ground_motions/seismomatch_20261104/original_component_register.csv) · [Matched register](../ground_motions/seismomatch_20261104/matched_component_register.csv)

```powershell
python 36_GROUND_MOTION_PROVENANCE.py --original-dir records/original --matched-dir records/matched --output audit/original-matched-lineage.json
```

Use a fresh output filename for each review. The CLI returns `0` when source and pair checks agree, `3` when missing files, source differences or pair timing require review, and `2` for an invalid command or existing output. The JSON can include private paths. Keep it with the local research evidence.

## Source and code basis

- PEER records are distributed as recorded and unscaled. Keep the original records and matching session logs so source hashes and applied scale factors can be traced independently. [PEER Ground Motion Database](https://ngawest2.berkeley.edu/)
- The NBC 105:2025 §9.3.2.2 scaling and spectral checks require their own evidence. The report records duration and PGA changes as provenance diagnostics. Review the recorded Gorkha duration change and Loma Prieta endpoint difference in the project runbook. [NBC clause 9 implementation matrix](../nbc105/clause_09_nonlinear_analysis_matrix.md) · [Original and matched motion runbook](../ground_motions/seismomatch_20261104/RUNBOOK.md)

Use the [Soil C preflight guide](35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md) for the project modal inputs and readiness checks. The report produced here concerns waveform provenance.
