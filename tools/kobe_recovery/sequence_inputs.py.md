# Soil C horizontal pairs for diagnostics

[The loader](sequence_inputs.py) reads the same [16 matched files and original clocks](suite_inputs.py.md#applied-axes-and-clocks) as the SI loader. It preserves the signed acceleration columns in **g**, so a consumer using the [native trial convention](../../components/nonlinear_time_history/taylor_native_research.py) applies the path factor 9.81 just once. The SI loader already includes that factor. Neither loader adds spectral scaling.

```python
from tools.kobe_recovery.sequence_inputs import load_cases

cases = load_cases()
for case in cases:
    print(case.event, case.orientation, case.samples_xy, case.dt_s)
```

Run `python -B -m tools.kobe_recovery.sequence_inputs` to print the metadata only. An optional directory argument replaces the local `Input_Records_V141` root. The [source register](../../docs/ground_motions/seismomatch_20261104/matched_component_register.csv) supplies the original filenames. A source can use those names in a flat folder or the event folders with `X.txt` and `Y.txt`. The [waveform parser](../verify_matched_waveforms.py) uses the same byte snapshot for each SHA-256 and sample array. All files must pass the registered unit, header, time grid, duration, peak acceleration and digest checks before any case is returned.

The tuple contains eight separate earthquake pairs in registered order, each with XY followed by YX. XY applies A to X and B to Y. YX exchanges them with unchanged signs. These are independent cases. The loader does not concatenate records, initialize the domain or choose an integration step.

| Case field | Meaning |
|---|---|
| `event`, `orientation` | Registered event name and applied order |
| `x_g`, `y_g` | Entire immutable matched arrays starting at time zero |
| `x_filename`, `y_filename`, `x_sha256`, `y_sha256` | Registered source identity in applied order |
| `dt_s`, `samples_xy` | Original sample spacing in seconds and counts including time zero |
| `steps`, `duration_s` | Number of intervals and last time shared by both original arrays |
| `review_required` | Event-specific review note from the [project runner](../../components/nonlinear_time_history/soil_c_nltha_suite.py) |
| `metadata()` | Identity, counts, both end times and diagnostic scope without sample values |

The common time is a bound for an explicitly shortened diagnostic. Loma Prieta A ends at 39.975 s, B at 39.980 s. Both tails remain intact. The full runner requires a named review and an explicit end policy. Gorkha needs separate processing provenance review for its 322.940 s pair. File identity alone cannot verify original matching factors or authorize the full suite.

[Tests](../../tests/test_sequence_inputs.py) cover both file layouts, component reversal, source changes, signed values and unequal tails. Set `M6_SOIL_C_RECORDS` to the matched directory to compare all 16 applied cases sample by sample with the SI loader. Do not commit waveform copies or diagnostic outputs.
