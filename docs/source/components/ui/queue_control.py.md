# Hold, resume and widen a working NLTHA queue

[Source](../../../../components/ui/queue_control.py) · [Run form](studio_damped_nltha.py.md) · [Pause of one solver](../nonlinear_time_history/pilot_control.py.md) · [Test](../../../../tests/test_queue_control.py)

| Function | What it does |
| --- | --- |
| `hold` | **Pause all** and **Resume all**. Writes or removes the empty file `HOLD` in each queue folder and pauses or releases every open run |
| `request_pause` | On release, records acknowledged pause boundaries in `Control/StudioPauses.jsonl` for the current worker. This prevents double counting sleep during a pause. |
| `apply` | Asks each open run to stop at its next accepted step. A run that still builds the model or applies gravity is listed as `setup` and is asked again later |
| `held` | True while the queue is on hold |
| `limit`, `set_limit` | Runs allowed at the same time, 1 to 7, read from `Workers.json` in the queue folder while the queue works. A missing or wrong file changes nothing |
| `ask_first`, `asked_first` | **Start selected** and **Queue order**. Asks the working queue to run one job next, to move it (`up`, `down`, `first`, `last`) or to `remove` it. The request is a small file `First_….json` in the queue folder and is read once |
| `stop_text`, `remove_text`, `closed_text` | What a stop closes, what leaves the queue, and why a closed run has no resume |

**Pause or stop.** A paused run waits between two accepted steps with its full state in memory. No solver setting changes, so the numbers stay the same. It needs its memory while it waits, and the PC must stay on or be hibernated. A stopped run is closed. OpenSees keeps the state of the building in memory only, so a closed run starts again from 0 s. Its recorded steps stay on disk and can still be drawn.

**More parallel runs.** The limit is only the highest number. The queue still starts the next run only when enough memory is free for it and for the growth of the runs that already work.

A queue that was started before this module does not read `Workers.json` or a request for the next place. It keeps its number and its order until it ends or is [handed over](studio_damped_nltha.py.md). **Pause all** still works for its runs while the form is open.
