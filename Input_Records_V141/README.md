# Registered SeismoMatch waveforms

Each event folder contains two matched acceleration histories in `g`. The register uses component `A` for `X.txt` and component `B` for `Y.txt`.

From the repository root, write the integrity report and its optional Markdown summary to a separate output directory.

```sh
python tools/verify_matched_waveforms.py --matched-dir Input_Records_V141 --checkout-layout --output audit/matched-source-integrity.json --markdown audit/matched-source-integrity.md
```

The reports describe the same verification run. JSON includes each component’s relative path and SHA-256, plus the sampling interval and end-time checks for each pair. Markdown summarizes component verification and pair timing. The tracked checkout is expected to return exit code `3` when all 16 components verify and Loma Prieta still needs an end-time policy. Exit code `2` means at least one source failed verification. Exit code `0` requires verified sources and synchronized pair timing.

Git checkout attributes specify CRLF line endings for the waveforms. Use a fresh checkout or the runbook’s `git checkout-index` procedure if your working copy contains LF-only files. The verifier hashes the original bytes of the selected files.

The original SeismoMatch scaling, spectral fit and full-duration NLTHA have separate evidence requirements. [Source verification runbook](../docs/ground_motions/seismomatch_20261104/RUNBOOK.md) · [Component register](../docs/ground_motions/seismomatch_20261104/matched_component_register.csv)
