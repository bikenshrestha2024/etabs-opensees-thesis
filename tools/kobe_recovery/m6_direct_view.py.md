# Direct NLTHA viewer and Studio links

Start the [queue](m6_direct_queue.py.md) first. In a second shell in One_Metre, run the following commands after the dashboard appears.

```powershell
D:\condaenvs\etabs_env312\python.exe -B StepDriver/m6_direct_view.py --link-studios
D:\condaenvs\etabs_env312\pythonw.exe -B StepDriver/m6_direct_view.py
```

The link command checks both project fingerprints and the identity of the shared page. It saves a local backup before inserting one relative link. Running it again leaves that link unchanged. A future regeneration of the Studio page requires rechecking the backup first.

The installed project uses OpenSeesStudio.exe in the user's LocalAppData/Programs/OpenSees Studio folder. For the portable edition in D:\IDM Downloads\Compressed\OpenSeesStudio-0.0.93-windows\OpenSeesStudio, the viewer copies the verified project path. Use Ctrl+O, Ctrl+V and Enter in that edition. Both review the same progress page. One OpenSeesPy process solves each orientation. Closing the viewer leaves both the controller and solver workers alone.

## Power and recovery

For the held four-worker session, use the [M6 power guide](m6_power.py.md). The expanded viewer includes a confirmed Windows Hibernate control and isolated rebuild controls for interrupted optimized jobs. Studio pages display results. Only the local desktop controls can request a power action.

## Verified peaks and held references

Start the [response monitor](m6_response_watch.py.md) before opening the viewer for a two-table display. The viewer selects `Evidence.json` at startup if present and opens `Evidence.html` for live details. Otherwise it uses `Live.json` and `Progress.html`. Reopen the viewer after the first evidence publication to switch sources. Use the monitor's `--link-studios` option to embed both tables. The viewer preserves a recognized evidence link.

The upper table shows accepted progress and the latest residual. The lower table shows peaks through the last verified interval. With a [reference hold](m6_reference_hold.py.md), the evidence monitor suppresses finish estimates for paused histories. The viewer also suppresses estimates if the selected source is over 90 seconds old while the queue has no exit record.
