# V141 reproducibility checks

This directory preserves three development scripts from the V141 package. Use the current replay command for the standalone slab check. The other two scripts depend on the original assembled workspace and its V141 runtime. [Original package notes](../archive/previous_versions/HISTORICAL_NOTES/PACKAGE_CONTENTS_V141.md)

| Original script | Evidence and current entry point |
| --- | --- |
| [Slab benchmark](benchmark_v141.py) | The portable runner executes the tracked script with an isolated working directory. A Linux OpenSeesPy replay reproduced all five saved meshes. Each balanced 144 kN within the benchmark tolerance. At 16×16 the maximum absolute beam-end moment was 23.122 kN m and the most negative vertical displacement was −0.850 mm. [Archived slab report](../Worked_Example_V141/V141_Slab_Benchmark.json) |
| [Formula and conversion checks](test_v141.py) | The archived report records formula counts and 50,400 kN from both assembled-load provenance and independent arithmetic. Current tests verify fixture-based formulas and sheet pagination. The original V141 export and an Excel calculation session are needed to recheck the original workbook. [Archived formula report](../Worked_Example_V141/V141_Formula_Validation.json) · [Current formula tests](../tests/verify_slab_full_gravity_factors.py) · [Pagination tests](../tests/test_slab_mesh_excel_paging.py) |
| [GUI and viewer smoke checks](gui_v141.py) | Full replay requires the original V141 rebuild, generated HTML inputs and a desktop session. The script also writes preview files and deletes its temporary beam-action export. Use an isolated copy for any historical replay. [Current overlay tests](../tests/test_saved_view_refresh.py) |

From the repository root, pass an existing project export or local diagnostics directory to the current runner.

```text
python tools/run_v141_slab_benchmark.py --project PATH
```

Each run writes a source-only manifest, a native process log and the checked JSON under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/V141_SLAB_BENCHMARK/<run-id>/`. The benchmark covers the archived 6 m panel with four edge beams and four corner supports. The original project rerun, Windows GUI and engineering acceptance remain unverified. [Runner and output guide](../docs/source/tools/run_v141_slab_benchmark.py.md)

The three tracked originals match the migration ledger after restoring CRLF line endings for comparison. The V141 release manifest records different checksums for those scripts. The replay manifest records the SHA-256 of the exact tracked copy it executes. [Migration ledger](../engineering/migration/TRACKED_FILES.csv) · [V141 release manifest](../archive/previous_versions/MANIFEST/MANIFEST_V141.json)
