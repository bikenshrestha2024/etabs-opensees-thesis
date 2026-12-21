# M6 opening records for the live display

New fitted runs identify Trial.json through `scope.fitted_trial_sha256` in both the gravity and progress receipts. The reader verifies both and checks the file before using its declared opening recorder and iteration limits. Conflicting embedded settings stop the check. This restores the 100 recorded series in the [phase report](phase_pilot.py.md) while retaining the legacy embedded format.

Pass the common accepted clock from the [device reader](m6_device_records.py.md) to [read_headers](m6_header_records.py). It reads files only and leaves all analysis and recorder settings unchanged.

```python
from tools.kobe_recovery.m6_device_records import read_devices
from tools.kobe_recovery.m6_header_records import read_headers

devices = read_devices(folder, end)
headers = read_headers(folder, devices["time_s"])
```

## Availability

An empty list means neither the progress nor the assembly receipt declares the Direct recorder. Display the channels as unavailable for this run. The older Direct XY and YX, SharedPair XY and original YX histories predate the recorder. Do not fabricate full opening histories from gauges or rejected corrections.

A declared recording requires both receipts to identify the same [opening recorder](m6_opening_history.py.md) and `Opening_Shears.csv`. Keep the matching `m6_opening_history.py` file beside the reader, including the original line endings for the source digest. An incomplete batch raises `IncompleteTail`, a subclass of `ValueError`. Preserve the last complete displayed prefix and identify the pending update. Missing files, inconsistent receipts, nonfinite values or invalid inventories require review. Distinguish them from a run with no recorder.

## Channels and checks

The result contains 100 dictionaries in native demand order. Each has `label`, `object` as text, integer `tag`, `story` as text, integer `level`, `bay`, `node_i` and `node_j`. The following lists have the same length and order as the supplied clock.

| List | Meaning |
|---|---|
| `shear_kN` | Signed vertical spring response at end J |
| `slip_mm` | UZ at J minus UZ at I, converted to millimetres |
| `tangent_kN_per_m` | Native material tangent, including zero or negative values |
| `work_kJ` | Signed trapezoidal shear–slip work starting at zero after gravity |
| `slip_reversal` | 1 for a sign change between consecutive nonzero slip increments, otherwise 0 |

The time-zero sample retains the gravity shear and slip. Every accepted subdivision must appear once. The reader checks the shared-node demand digest, all 100 spring tags in the native area map, opening 829, the opening 474 gauge pair and the consecutive duplicate J nodes used by the [header builder](../../components/model/lintel_beam_hinge.py). Other I nodes are checked for uniqueness and consistency against the recorded gravity rows. The reader independently recomputes work and reversal flags.

The tangent describes the accepted shear material only. The recorder cannot recover failed iterates, prove yielding or identify a cause of rejection. Open-path work includes recoverable energy and is already part of the structural balance.

Run `python -B -m pytest -q tests/test_m6_header_records.py` for tests using the actual CSV writer with synthetic responses. They do not exercise a building solve.
