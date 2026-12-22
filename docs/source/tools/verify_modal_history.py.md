# verify_modal_history.py

[`tools/verify_modal_history.py`](../../../tools/verify_modal_history.py) checks
[`modal_history.py`](../components/linear_time_history/modal_history.py.md) in two ways.

**Against direct integration.** The assembled elastic building is integrated with all degrees of freedom for the first seconds of one
pair (Newmark average acceleration, `Linear -factorOnce`, Rayleigh damping at modes 1 and 9) and the modal solution uses the same
damping. The direct run records with `StepRecorder`, so the check covers that recorder too. V156, Kobe, 8 s: about 16 minutes.

```sh
python tools/verify_modal_history.py --model-folder PROJECT --mrsm-dir MRSM_OUTPUT --output-dir OUT --event Kobe --seconds 8
```

It writes `Modal_History_Verification.csv` (every channel, with and without the static correction) and `.json`.

**Sensitivity of the suite.** Number of modes, static correction, step, damping ratio and Rayleigh damping, for all eight pairs:

```sh
python tools/verify_modal_history.py --sensitivity --mrsm-dir MRSM_OUTPUT --output-dir OUT
```

It writes `Modal_History_Sensitivity.csv`: the largest change of a channel over all its rows, in percent of its largest value.

Results for V156: [modal time history](../../validation/modal_time_history/README.md).
