# V143 MRSM reference archive audit

[`Verification_V143/`](../../../Verification_V143/) holds the historical comparison PNG and a plotting script. The 1,440 × 1,200 PNG opens and its SHA-256 matches both V143 and V144 release manifests. The current script SHA-256 differs from both manifests, including after CRLF normalization. Both archived blobs are preserved.

The historical script edits a local copy of `case_review.py`, reads results from an absolute Windows path, and replaces the model-build function with a deliberate stop. Its `PASS` message covers the input handoff only. Both horizontal paths are chosen by the same first-file lookup. The exact V143 runtime, source result files, and native solver run are unavailable in the checkout. For current numerical plots and workbooks, select the intended saved run in [Module 23](../../programs/13_RESPONSE_SPECTRUM.md).

## Inspect or copy the archived figure

From the repository root with Python and Pillow available:

```text
python tools/audit_mrsm_reference_archive.py
python tools/audit_mrsm_reference_archive.py --output-root <existing-writable-folder>
```

The first command prints JSON and creates no files. With `--output-root`, a new `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MRSM_REFERENCE_ARCHIVE/` case holds `02_RESULTS/MRSM_Reference_Audit.json` and, when the PNG is readable and matches both manifests, `04_FIGURES/MRSM_comparison.png`. The script is read as bytes. The command exits 0 when the figure verifies and records the independent script digest result in JSON. An unverified figure yields exit 1, a failed manifest, and no PNG copy. A readable verified figure receives `PREFLIGHT_ONLY_NO_SOLVER_RUN` with engineering acceptance `NOT_VERIFIED`.

Run `python -m pytest -q tests/test_mrsm_reference_archive.py` to exercise the real snapshot, archive write refusal, and invalid figure handling. [Audit source](../../../tools/audit_mrsm_reference_archive.py)
