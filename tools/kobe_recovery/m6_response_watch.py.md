# Review verified M6 response histories

Run from One_Metre after the [queue](m6_direct_queue.py.md) creates `Live.json`. Stage this script beside the queue, trial, viewer, [committed-state reader](m6_committed_summary.py.md) and [comparison reader](m6_step_compare.py.md) in StepDriver. A single invocation publishes `Evidence.json` and `Evidence.html` in the private Direct directory. It leaves solver folders unchanged.

```powershell
D:\condaenvs\etabs_env312\python.exe -B StepDriver/m6_response_watch.py
D:\condaenvs\etabs_env312\python.exe -B -u StepDriver/m6_response_watch.py --watch
```

Choose the first command for a snapshot or the second for continuous updates. The watcher polls every 20 seconds and stops after publishing a cycle that sees the queue exit record. Add `--link-studios` to verify the two Studio projects and embed the evidence page in their shared results page. This option saves a private backup before the first insertion and replaces the recognized older progress link. The default leaves the Studio page alone.

## Reading the two tables

* The upper table reads accepted progress, retries, the latest force residual and projected finish times. [Held references](m6_reference_hold.py.md) lose their finish estimates. A hold update at least 90 seconds old prompts **Verify pause**. An unfinished queue without a fresh update for over 90 seconds also loses estimates.
* The lower table covers only the two optimized trials. It uses the latest complete 10 ms boundary common to the queue and trial receipts. Checks include all accepted subdivisions through that boundary. During a watch, the reader typically rescans every 0.01 simulated seconds before 0.50 s, then every 0.10 s or when the status changes. A partially written tail leaves the last verified values on screen.
* Wall 405 bottom Fz and vertical strain preserve the signs of their largest absolute readings. FVD force is the largest magnitude over the verified damper set. Force and moment residuals are separate maxima across free equations. Gap divides peak absolute energy error by peak absolute input work. Small early inputs can magnify the percentage.
* Seconds per 10 ms use cumulative dynamic elapsed time from the receipt, including retries and excluding gravity. The receipt may be ahead of the checked response window. A paused or stale history needs a process check before interpreting timing.

Open the [viewer](m6_direct_view.py.md) after the first publication to see both tables. These diagnostics do not establish full-record completion or engineering acceptance.
